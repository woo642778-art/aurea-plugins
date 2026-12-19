#!/usr/bin/env python3
"""Generator: BorisFX Continuum (BCC) rebuild of Claude's cx_all bundle (53).

Independent from-scratch counterparts. Original AE search names ("BCC ..."),
original main controls first, promo defaults, finishing last, 50-65 functional
params, 14 presets (Default lists all defaults; app rejects empty sets).
Writes claude-src/cx_all/<slug>/{plugin.json,passN.frag}; shared.glsl prepended.
"""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "claude-src" / "cx_all"
SHARED = (ROOT / "tools" / "shared.glsl").read_text(encoding="utf-8")


def F(i, label, d, lo, hi): return {"id": i, "type": "float", "label": label, "default": d, "min": lo, "max": hi}
def I(i, label, d, lo, hi): return {"id": i, "type": "int", "label": label, "default": d, "min": lo, "max": hi}
def B(i, label, d=False): return {"id": i, "type": "bool", "label": label, "default": d}
def E(i, label, options, d=0): return {"id": i, "type": "enum", "label": label, "options": options, "default": d}
def C(i, label, d): return {"id": i, "type": "color", "label": label, "default": d}
def P(i, label, d): return {"id": i, "type": "point", "label": label, "default": d}
def A(i, label, d=0): return {"id": i, "type": "angle", "label": label, "default": d, "min": -360, "max": 360}
def L(i, label): return {"id": i, "type": "layerImage", "label": label}

BLEND = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light", "Hard Light", "Darken", "Lighten", "Difference", "Exclusion", "Subtract"]
EDGE = ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"]
QUALITY = ["Fast (16 taps)", "Medium (32 taps)", "High (48 taps)", "Ultra (64 taps)"]
COMPARE = ["Off", "Side By Side", "Wipe"]
CHANNEL = ["Luma", "Red", "Green", "Blue", "Alpha", "Saturation"]

# Common secondary (BCC-style common controls) + finishing, appended after core.
COMMON = [
    E("compareMode", "Compare Mode", COMPARE, 0),
    F("comparePos", "Compare Position (%)", 50, 0, 100),
    E("edgeMode", "Edge Mode", EDGE, 1),
    E("quality", "Quality", QUALITY, 2),
    F("seed", "Random Seed", 7, 0, 999),
    B("autoAnimate", "Auto Animate", True),
    F("animSpeed", "Animation Speed (x)", 1, 0, 4),
    F("animPhase", "Animation Phase (s)", 0, 0, 60),
]
FINISH = [
    F("finBrightness", "Finish: Brightness (%)", 0, -100, 100),
    F("finContrast", "Finish: Contrast (%)", 0, -100, 100),
    F("finSaturation", "Finish: Saturation (%)", 0, -100, 100),
    A("finHue", "Finish: Hue Shift (deg)", 0),
    F("finGamma", "Finish: Gamma", 1, 0.2, 3),
    F("finGlowAmt", "Finish: Glow Amount (%)", 0, 0, 200),
    F("finGlowRadius", "Finish: Glow Radius (px)", 24, 0, 200),
    F("finGlowThresh", "Finish: Glow Threshold (%)", 60, 0, 100),
    F("finGrainAmt", "Finish: Grain Amount (%)", 0, 0, 100),
    F("finGrainSize", "Finish: Grain Size (px)", 1.5, 0.5, 8),
    F("finVignette", "Finish: Vignette (%)", 0, -100, 100),
    F("mixOriginal", "Mix with Original (%)", 0, 0, 100),
]

CX_COMMON = r"""
float cx_time() { return (autoAnimate > 0.5 ? aurea.time.x * animSpeed : 0.0) + animPhase; }
int cx_taps() { int q = int(floor(quality + 0.5)); return q == 0 ? 16 : (q == 1 ? 32 : (q == 2 ? 48 : 64)); }
vec2 cx_edge_uv(vec2 q_uv) {
    int q_m = int(floor(edgeMode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) { vec2 q_w = mod(q_uv, vec2(2.0)); return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w)); }
    return q_uv;
}
vec4 cx_src(vec2 q_uv) { return fx_src(cx_edge_uv(q_uv)); }
vec4 cx_straight(vec2 q_uv) { return fx_straight(cx_src(q_uv)); }
vec3 cx_sat(vec3 q_c, float q_a) { float q_l = fx_luma(q_c); return max(mix(vec3(q_l), q_c, q_a), vec3(0.0)); }
vec3 cx_hue(vec3 q_c, float q_a) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_a / 6.2831853);
    return fx_hsv2rgb(q_h);
}
float cx_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_c.r; if (q_m == 2) return q_c.g; if (q_m == 3) return q_c.b;
    if (q_m == 4) return q_c.a;
    if (q_m == 5) { float q_mx = max(q_c.r, max(q_c.g, q_c.b)); float q_mn = min(q_c.r, min(q_c.g, q_c.b)); return q_mx - q_mn; }
    return fx_luma(q_c.rgb);
}
vec4 cx_blur(vec2 q_uv, float q_radius) {
    if (q_radius < 0.5) return cx_src(q_uv);
    int q_taps = cx_taps(); vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_wt = exp(-2.2 * q_t);
        q_sum += cx_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_t))) * q_wt;
        q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
// Edge-preserving smoothing (bilateral over golden disc).
vec4 cx_smooth(vec2 q_uv, float q_radius, float q_range) {
    if (q_radius < 0.5) return cx_src(q_uv);
    int q_taps = cx_taps(); vec4 q_c0 = cx_src(q_uv);
    vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        vec4 q_s = cx_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_t)));
        float q_d = length(q_s.rgb - q_c0.rgb) + abs(q_s.a - q_c0.a);
        float q_wt = exp(-2.2 * q_t) * exp(-q_d * q_d / max(q_range * q_range, 1e-5));
        q_sum += q_s * q_wt; q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
// Sobel edge magnitude (luma) at px offset scale.
float cx_edge(vec2 q_uv, float q_scale) {
    vec2 q_e = fx_uv(vec2(q_scale));
    float q_tl = fx_luma(cx_src(q_uv + vec2(-q_e.x, -q_e.y)).rgb);
    float q_tc = fx_luma(cx_src(q_uv + vec2(0.0, -q_e.y)).rgb);
    float q_tr = fx_luma(cx_src(q_uv + vec2(q_e.x, -q_e.y)).rgb);
    float q_ml = fx_luma(cx_src(q_uv + vec2(-q_e.x, 0.0)).rgb);
    float q_mr = fx_luma(cx_src(q_uv + vec2(q_e.x, 0.0)).rgb);
    float q_bl = fx_luma(cx_src(q_uv + vec2(-q_e.x, q_e.y)).rgb);
    float q_bc = fx_luma(cx_src(q_uv + vec2(0.0, q_e.y)).rgb);
    float q_br = fx_luma(cx_src(q_uv + vec2(q_e.x, q_e.y)).rgb);
    float q_gx = (q_tr + 2.0 * q_mr + q_br) - (q_tl + 2.0 * q_ml + q_bl);
    float q_gy = (q_bl + 2.0 * q_bc + q_br) - (q_tl + 2.0 * q_tc + q_tr);
    return length(vec2(q_gx, q_gy));
}
vec2 cx_grad(vec2 q_uv, float q_scale) {
    vec2 q_e = fx_uv(vec2(q_scale));
    float q_x = fx_luma(cx_src(q_uv + vec2(q_e.x, 0.0)).rgb) - fx_luma(cx_src(q_uv - vec2(q_e.x, 0.0)).rgb);
    float q_y = fx_luma(cx_src(q_uv + vec2(0.0, q_e.y)).rgb) - fx_luma(cx_src(q_uv - vec2(0.0, q_e.y)).rgb);
    return vec2(q_x, q_y);
}
vec3 cx_posterize(vec3 q_c, float q_levels) {
    float q_n = max(q_levels, 2.0);
    return floor(clamp(q_c, 0.0, 1.0) * (q_n - 1.0) + 0.5) / (q_n - 1.0);
}
float cx_grain(vec2 q_uv, float q_size, float q_frame) {
    vec2 q_p = floor(fx_px(q_uv) / max(q_size, 0.5));
    return fx_hash(q_p + vec2(seed * 17.31 + q_frame * 91.7, seed * 3.97 - q_frame * 57.3)) * 2.0 - 1.0;
}
vec4 cx_finish(vec2 q_uv, vec4 q_col) {
    vec4 q_orig = cx_straight(q_uv);
    vec3 q_c = max(q_col.rgb, vec3(0.0));
    q_c *= 1.0 + finBrightness / 100.0;
    q_c = (q_c - 0.18) * (1.0 + finContrast / 100.0) + 0.18;
    q_c = cx_sat(max(q_c, vec3(0.0)), 1.0 + finSaturation / 100.0);
    if (abs(finHue) > 0.001) q_c = cx_hue(q_c, finHue);
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    if (finGlowAmt > 0.01) {
        vec4 q_b = fx_straight(cx_blur(q_uv, finGlowRadius));
        q_c += fx_bright(vec4(q_b.rgb, 1.0), finGlowThresh / 100.0, 0.25).rgb * (finGlowAmt / 100.0);
    }
    if (finGrainAmt > 0.01) {
        float q_g = cx_grain(q_uv, finGrainSize, floor(cx_time() * 24.0));
        q_c += q_g * (finGrainAmt / 100.0) * 0.25;
    }
    if (abs(finVignette) > 0.01) {
        vec2 q_d = q_uv - 0.5; q_d.x *= aurea.region.z / max(aurea.region.w, 1.0);
        float q_v = smoothstep(0.25, 0.95, length(q_d) * 1.4);
        q_c *= 1.0 - q_v * (finVignette / 100.0);
    }
    float q_a = clamp(q_col.a, 0.0, 1.0);
    vec3 q_out = mix(q_c, q_orig.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));
    float q_oa = mix(q_a, q_orig.a, clamp(mixOriginal / 100.0, 0.0, 1.0));
    int q_cm = int(floor(compareMode + 0.5));
    if (q_cm == 1) { float q_s = step(comparePos / 100.0, q_uv.x); q_out = mix(q_orig.rgb, q_out, q_s); q_oa = mix(q_orig.a, q_oa, q_s); }
    if (q_cm == 2) { float q_s = smoothstep(comparePos / 100.0 - 0.002, comparePos / 100.0 + 0.002, q_uv.x); q_out = mix(q_orig.rgb, q_out, q_s); q_oa = mix(q_orig.a, q_oa, q_s); }
    return fx_out(vec4(max(q_out, vec3(0.0)), q_oa));
}
"""

EFFECTS = []


def effect(slug, name, category, desc, params, core, presets, margin=64, passes=None, extra=""):
    EFFECTS.append(dict(slug=slug, name=name, category=category, desc=desc,
                        params=params, core=core, presets=presets, margin=margin,
                        passes=passes, extra=extra))


def defaults_of(params):
    out = {}
    for p in params:
        if p["type"] in ("curve", "gradient", "layerImage"):
            continue
        out[p["id"]] = p["default"]
    return out


def build(e):
    params = e["params"] + COMMON + FINISH
    assert 50 <= len(params) <= 65, (e["slug"], len(params))
    ids = [p["id"] for p in params]
    assert len(set(ids)) == len(ids), e["slug"]
    presets = [{"id": "default", "name": "Default", "set": defaults_of(params)}]
    for pname, pset in e["presets"]:
        assert pset, (e["slug"], pname)
        for k, v in pset.items():
            assert k in ids, (e["slug"], pname, k)
        presets.append({"id": pname.lower().replace(" ", "-").replace("/", "-"),
                        "name": pname, "set": pset})
    assert len(presets) == 14, (e["slug"], len(presets))
    desc_en = (e["desc"] + f' Independent counterpart of the Boris FX Continuum filter "{e["name"]}" '
               "for AUREA, written from scratch. Not affiliated with or endorsed by Boris FX.")
    desc_pt = (e["desc"] + f' Equivalente independente do filtro "{e["name"]}" do Boris FX Continuum '
               "para o AUREA, escrito do zero. Sem vinculo com a Boris FX.")
    assert len(desc_en) <= 512 and len(desc_pt) <= 512, (e["slug"], len(desc_en), len(desc_pt))
    assert len(e["category"]) <= 32
    passes = e["passes"] or [{"shader": "pass1.frag"}]
    manifest = {
        "aureaPlugin": 3.1,
        "id": f"community.borisfx-continuum.{e['slug']}",
        "version": "2.0.0",
        "author": "aurea-plugins (independent implementation)",
        "name": {"en": e["name"], "pt-BR": e["name"]},
        "description": {"en": desc_en, "pt-BR": desc_pt},
        "category": e["category"],
        "kind": "shader",
        "params": params,
        "presets": presets,
        "passes": passes,
        "margin": e["margin"],
    }
    d = OUT / e["slug"]
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    (d / "plugin.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    if e["passes"]:
        # multi-pass: core provides full shader bodies per pass in extra dict
        for fname, body in e["extra"].items():
            (d / fname).write_text(SHARED + CX_COMMON + body, encoding="utf-8")
    else:
        body = e["extra"] + "\n" + e["core"] + "\nvec4 aurea_main(vec2 uv) { return cx_finish(uv, cx_core(uv)); }\n"
        (d / "pass1.frag").write_text(SHARED + CX_COMMON + body, encoding="utf-8")
    # unused param check
    src = ""
    for f in d.glob("*.frag"):
        src += f.read_text(encoding="utf-8")
    unused = [i for i in ids if src.count(i) == 0]
    assert not unused, (e["slug"], unused)
    print(f"{e['slug']}: {e['name']} [{e['category']}] {len(params)} params, {len(presets)} presets, {len(passes)} passes")


def main():
    for e in EFFECTS:
        build(e)
    print(f"total {len(EFFECTS)}")

# ============================ A: film / art / transitions ============================
effect("bleach-bypass", "BCC Bleach Bypass", "BCC Film Style",
 "Skip-bleach print look: retained silver adds a neutral-density luminance image over the dyes, deepening blacks, hardening contrast and muting colour.",
 [F("amount","Amount (%)",70,0,100), F("silver","Silver Retention (%)",65,0,100),
  F("saturation","Saturation (%)",-35,-100,100), F("contrast","Contrast (%)",25,-100,100),
  F("blackPoint","Black Point (%)",8,0,60), F("whitePoint","White Point (%)",96,40,100),
  F("shoulder","Print Shoulder (%)",40,0,100), F("toe","Print Toe (%)",30,0,100),
  F("temperature","Temperature (%)",0,-100,100), F("tint","Tint (%)",0,-100,100),
  F("shadowTintAmt","Shadow Tint Amount (%)",0,0,100), C("shadowTint","Shadow Tint","#1a2a3a"),
  F("highlightTintAmt","Highlight Tint Amount (%)",0,0,100), C("highlightTint","Highlight Tint","#f2e4c8"),
  F("midtoneProtect","Midtone Protection (%)",30,0,100), F("skinProtect","Skin Protection (%)",25,0,100),
  F("detail","Detail / Local Contrast (%)",20,0,100), F("detailRadius","Detail Radius (px)",18,2,80),
  F("halationAmt","Halation Amount (%)",0,0,100), F("halationRadius","Halation Radius (px)",24,2,120),
  C("halationColor","Halation Color","#ff3a1a"), F("grainAmt","Grain Amount (%)",12,0,100),
  F("grainSize","Grain Size (px)",1.6,0.5,8), F("grainShadow","Grain in Shadows (%)",70,0,100),
  F("fade","Fade / Lift (%)",0,0,60), F("vignetteAmt","Vignette Amount (%)",15,0,100),
  F("vignetteSize","Vignette Size (%)",70,10,150), E("blendMode","Blend Mode",BLEND,0),
  F("blendAmt","Blend Amount (%)",100,0,100), F("gammaIn","Input Gamma",1,0.4,2.5)],
 r"""
vec4 cx_core(vec2 uv) {
    vec4 src = cx_straight(uv);
    vec3 c = pow(max(src.rgb, vec3(0.0)), vec3(gammaIn));
    float luma = fx_luma(c);
    // Retained silver: neutral density proportional to luminance, multiplied over dyes.
    float silverImg = pow(clamp(luma, 0.0, 1.0), 0.75);
    vec3 bleached = c * mix(vec3(1.0), vec3(1.0 - silverImg * 0.85), silver / 100.0);
    bleached = cx_sat(bleached, 1.0 + saturation / 100.0);
    float bp = blackPoint / 100.0; float wp = max(whitePoint / 100.0, bp + 0.05);
    bleached = clamp((bleached - bp) / (wp - bp), 0.0, 2.0);
    // Print curve with toe/shoulder (soft filmic).
    float toeK = toe / 100.0; float shK = shoulder / 100.0;
    vec3 printC = bleached / (bleached + mix(0.55, 0.25, shK));
    printC *= mix(1.55, 1.25, shK);
    printC = mix(printC, pow(max(printC, vec3(0.0)), vec3(1.0 + toeK * 0.6)), toeK * (1.0 - smoothstep(0.0, 0.45, printC)));
    printC = (printC - 0.18) * (1.0 + contrast / 100.0) + 0.18;
    float midW = 1.0 - abs(fx_luma(printC) * 2.0 - 1.0);
    printC = mix(printC, c, clamp(midW, 0.0, 1.0) * midtoneProtect / 100.0 * 0.5);
    // Skin protection: warm hues pulled back toward source.
    vec3 hsv = fx_rgb2hsv(max(c, vec3(0.0)));
    float skinW = smoothstep(0.12, 0.02, abs(hsv.x - 0.06)) * smoothstep(0.08, 0.3, hsv.y);
    printC = mix(printC, c, skinW * skinProtect / 100.0);
    printC.r *= 1.0 + temperature / 250.0; printC.b *= 1.0 - temperature / 250.0;
    printC.g *= 1.0 - tint / 300.0;
    float l2 = fx_luma(printC);
    printC = mix(printC, shadowTint.rgb * (0.25 + l2), shadowTintAmt / 100.0 * (1.0 - smoothstep(0.0, 0.5, l2)));
    printC = mix(printC, highlightTint.rgb * max(l2, 0.35), highlightTintAmt / 100.0 * smoothstep(0.5, 1.0, l2));
    if (detail > 0.01) {
        vec3 blurC = fx_straight(cx_blur(uv, detailRadius)).rgb;
        printC += (printC - blurC) * (detail / 100.0) * 0.8;
    }
    if (halationAmt > 0.01) {
        vec3 hi = fx_straight(cx_blur(uv, halationRadius)).rgb;
        float hiW = smoothstep(0.55, 1.0, fx_luma(hi));
        printC += halationColor.rgb * hiW * halationAmt / 100.0 * 0.6;
    }
    float g = cx_grain(uv, grainSize, floor(cx_time() * 24.0));
    printC += g * (grainAmt / 100.0) * 0.18 * mix(1.0, 1.0 - l2, grainShadow / 100.0);
    printC = mix(printC, printC * (1.0 - fade / 200.0) + fade / 200.0, fade / 100.0);
    vec2 vd = uv - 0.5; vd.x *= aurea.region.z / max(aurea.region.w, 1.0);
    printC *= 1.0 - smoothstep(vignetteSize / 200.0, vignetteSize / 100.0, length(vd)) * vignetteAmt / 100.0;
    vec3 blended = fx_blend(src.rgb, max(printC, vec3(0.0)), blendMode);
    vec3 outC = mix(src.rgb, blended, clamp(amount / 100.0, 0.0, 1.0) * clamp(blendAmt / 100.0, 0.0, 1.0));
    return vec4(outC, src.a);
}""",
 [("War Film",{"amount":90,"silver":85,"saturation":-60,"contrast":40,"temperature":-25,"grainAmt":30}),
  ("Metallic",{"amount":100,"silver":100,"saturation":-80,"contrast":55,"detail":45}),
  ("Soft Skip",{"amount":45,"silver":40,"saturation":-15,"contrast":10,"shoulder":65}),
  ("Warm Print",{"amount":75,"temperature":45,"highlightTintAmt":35,"shadowTintAmt":20}),
  ("Cold Steel",{"amount":85,"temperature":-55,"shadowTintAmt":45,"saturation":-50}),
  ("Faded Archive",{"amount":60,"fade":35,"blackPoint":18,"grainAmt":40,"vignetteAmt":35}),
  ("High Contrast",{"amount":95,"contrast":70,"blackPoint":15,"whitePoint":88,"toe":55}),
  ("Skin Friendly",{"amount":65,"skinProtect":80,"saturation":-20,"midtoneProtect":60}),
  ("Noir Silver",{"amount":100,"saturation":-100,"silver":90,"contrast":45,"vignetteAmt":40}),
  ("Halation Glow",{"amount":70,"halationAmt":55,"halationRadius":40,"temperature":20}),
  ("Gritty 16mm",{"amount":80,"grainAmt":65,"grainSize":2.6,"detail":35,"fade":12}),
  ("Clean Commercial",{"amount":40,"silver":35,"saturation":-10,"contrast":15,"detail":25}),
  ("Deep Blacks",{"amount":90,"blackPoint":22,"toe":70,"contrast":35,"shadowTintAmt":25})],
 margin=128)

effect("blur-dissolve", "BCC Blur Dissolve", "BCC Transitions",
 "Transition that dissolves through a heavy blur: the outgoing image blurs and blooms as the reveal layer sharpens in, driven by Percent Done.",
 [F("percentDone","Percent Done (%)",50,0,100), L("revealLayer","Layer to Reveal"),
  F("blurAmount","Blur Amount (px)",60,0,300), F("blurCurve","Blur Curve (%)",50,0,100),
  E("blurType","Blur Type",["Gaussian","Box","Disc Bokeh","Directional"],0),
  A("blurAngle","Blur Angle (deg)",0), F("brightnessPeak","Brightness Peak (%)",25,0,200),
  F("saturationPeak","Saturation Peak (%)",0,-100,100), F("zoomAmt","Zoom Amount (%)",8,0,60),
  P("zoomCenter","Zoom Center",[0.5,0.5]), F("crossfade","Crossfade Softness (%)",60,0,100),
  F("glowAmt","Glow Amount (%)",20,0,200), F("glowThresh","Glow Threshold (%)",55,0,100),
  C("glowColor","Glow Color","#ffffff"), F("chromaAmt","Chromatic Aberration (px)",4,0,40),
  F("chromaAngle","Chromatic Angle (deg)",0,-180,180), B("animateAuto","Auto Animate (clip length)",False),
  F("autoDuration","Auto Duration (s)",2,0.2,10), F("holdIn","Hold In (%)",0,0,50),
  F("holdOut","Hold Out (%)",0,0,50), E("easing","Easing",["Linear","Smooth","Ease In","Ease Out","Ease In Out"],1),
  F("revealBlur","Reveal Blur Scale (%)",80,0,200), F("sourceBlur","Source Blur Scale (%)",100,0,200),
  F("alphaFade","Alpha Fade (%)",0,0,100), F("grainAmt","Grain Amount (%)",0,0,100),
  F("vignetteAmt","Vignette at Peak (%)",0,0,100), E("blendMode","Blend Mode",BLEND,0),
  F("blendAmt","Blend Amount (%)",100,0,100), B("reverse","Reverse Direction",False),
  F("midpoint","Midpoint (%)",50,10,90)],
 r"""
vec4 cx_reveal(vec2 uv) {
    if (revealLayer_connected) return fx_straight(textureLod(revealLayer, cx_edge_uv(uv), 0.0));
    vec4 s = cx_straight(uv);
    return vec4(cx_sat(s.rgb, 1.35) * 1.08, s.a);
}
vec4 cx_blur_img(vec2 uv, float radius, bool isReveal) {
    if (radius < 0.5) return isReveal ? cx_reveal(uv) : cx_straight(uv);
    int taps = cx_taps(); vec4 sum = vec4(0.0); float wsum = 0.0;
    int bt = int(floor(blurType + 0.5));
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        vec2 off;
        float w;
        if (bt == 3) { float s = t * 2.0 - 1.0; off = fx_dir(blurAngle) * s * radius; w = exp(-2.0 * s * s); }
        else if (bt == 1) { float a = float(i) * 2.39996323; off = vec2(cos(a), sin(a)) * radius * sqrt(t); w = 1.0; }
        else if (bt == 2) { float a = float(i) * 2.39996323; off = vec2(cos(a), sin(a)) * radius * sqrt(t); w = 0.65 + 0.35 * t; }
        else { float a = float(i) * 2.39996323; off = vec2(cos(a), sin(a)) * radius * sqrt(t); w = exp(-2.6 * t); }
        vec2 suv = uv + fx_uv(off);
        sum += (isReveal ? cx_reveal(suv) : cx_straight(suv)) * w; wsum += w;
    }
    return sum / max(wsum, 1e-5);
}
vec4 cx_core(vec2 uv) {
    float p = percentDone / 100.0;
    if (animateAuto > 0.5) p = clamp(aurea.time.x / max(autoDuration, 0.05), 0.0, 1.0);
    if (reverse > 0.5) p = 1.0 - p;
    p = clamp((p - holdIn / 100.0) / max(1.0 - (holdIn + holdOut) / 100.0, 0.05), 0.0, 1.0);
    int ez = int(floor(easing + 0.5));
    if (ez == 1) p = p * p * (3.0 - 2.0 * p);
    else if (ez == 2) p = p * p;
    else if (ez == 3) p = 1.0 - (1.0 - p) * (1.0 - p);
    else if (ez == 4) p = p < 0.5 ? 2.0 * p * p : 1.0 - pow(-2.0 * p + 2.0, 2.0) * 0.5;
    float mid = midpoint / 100.0;
    float bell = exp(-pow((p - mid) / max(0.18 + blurCurve / 220.0, 0.05), 2.0));
    float srcBell = smoothstep(0.0, mid, p) * (1.0 - smoothstep(mid, 1.0, p) * 0.35);
    float revBell = smoothstep(mid, 1.0, p) * 0.0 + (1.0 - smoothstep(0.0, mid, p)) + bell * 0.4;
    float zoom = 1.0 + (zoomAmt / 100.0) * bell;
    vec2 zuv = zoomCenter + (uv - zoomCenter) / zoom;
    vec4 srcB = cx_blur_img(zuv, blurAmount * sourceBlur / 100.0 * srcBell, false);
    vec4 revB = cx_blur_img(zuv, blurAmount * revealBlur / 100.0 * clamp(revBell, 0.0, 1.0) * (1.0 - p), true);
    float soft = crossfade / 100.0;
    float mixT = smoothstep(mid - 0.25 * soft - 0.001, mid + 0.25 * soft + 0.001, p);
    vec4 col = mix(srcB, revB, mixT);
    col.rgb *= 1.0 + (brightnessPeak / 100.0) * bell;
    col.rgb = cx_sat(col.rgb, 1.0 + (saturationPeak / 100.0) * bell);
    if (chromaAmt > 0.01 && bell > 0.01) {
        vec2 coff = fx_uv(fx_dir(radians(chromaAngle)) * chromaAmt * bell);
        col.r = mix(col.r, cx_straight(uv + coff).r, 0.7);
        col.b = mix(col.b, cx_straight(uv - coff).b, 0.7);
    }
    if (glowAmt > 0.01) {
        vec3 hi = fx_bright(vec4(col.rgb, 1.0), glowThresh / 100.0, 0.3).rgb;
        col.rgb += hi * glowColor.rgb * (glowAmt / 100.0) * bell;
    }
    col.a *= 1.0 - (alphaFade / 100.0) * bell * 0.5;
    col.rgb += cx_grain(uv, 1.5, floor(cx_time() * 24.0)) * (grainAmt / 100.0) * 0.2 * bell;
    vec2 vd = uv - 0.5;
    col.rgb *= 1.0 - smoothstep(0.3, 0.85, length(vd)) * (vignetteAmt / 100.0) * bell;
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col.rgb, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, col.a, blendAmt / 100.0));
}""",
 [("Soft Dream",{"percentDone":50,"blurAmount":90,"brightnessPeak":45,"glowAmt":50,"crossfade":85}),
  ("Hard Cut Blur",{"percentDone":50,"blurAmount":35,"crossfade":15,"easing":0}),
  ("Zoom Through",{"percentDone":50,"zoomAmt":35,"blurAmount":70,"brightnessPeak":35}),
  ("Bokeh Melt",{"percentDone":50,"blurType":2,"blurAmount":110,"glowAmt":35}),
  ("Directional Whip",{"percentDone":50,"blurType":3,"blurAngle":90,"blurAmount":140,"zoomAmt":15}),
  ("Flash Peak",{"percentDone":50,"brightnessPeak":130,"blurAmount":55,"glowAmt":70,"glowThresh":35}),
  ("Chromatic Split",{"percentDone":50,"chromaAmt":22,"blurAmount":65,"saturationPeak":40}),
  ("Slow Auto",{"animateAuto":True,"autoDuration":3.5,"blurAmount":75,"easing":4}),
  ("Early Midpoint",{"percentDone":35,"midpoint":30,"blurAmount":80}),
  ("Late Midpoint",{"percentDone":65,"midpoint":70,"blurAmount":80}),
  ("Desaturated Peak",{"percentDone":50,"saturationPeak":-85,"brightnessPeak":20,"blurAmount":85}),
  ("Box Smear",{"percentDone":50,"blurType":1,"blurAmount":95,"crossfade":70}),
  ("Subtle",{"percentDone":50,"blurAmount":28,"brightnessPeak":8,"glowAmt":5,"zoomAmt":3})],
 margin=256)

effect("bulge", "BCC Bulge", "BCC Warp",
 "Spherical bulge or pinch around a center point with horizontal/vertical radii, falloff shaping and optional glass-like highlight and refraction tint.",
 [P("center","Center",[0.5,0.5]), F("horizontalRadius","Horizontal Radius (px)",260,10,1200),
  F("verticalRadius","Vertical Radius (px)",260,10,1200), F("amount","Bulge Amount (%)",55,-100,100),
  E("falloff","Falloff",["Smooth","Linear","Spherical","Gaussian","Inverse"],0),
  F("falloffPower","Falloff Power",1.4,0.3,4), A("rotation","Rotation (deg)",0),
  F("centerShiftX","Center Shift X (px)",0,-400,400), F("centerShiftY","Center Shift Y (px)",0,-400,400),
  F("edgeSoftness","Edge Softness (%)",35,0,100), B("pinchMode","Pinch Instead of Bulge",False),
  F("asymmetry","Asymmetry (%)",0,-100,100), F("twist","Twist (deg)",0,-180,180),
  F("highlightAmt","Glass Highlight (%)",18,0,100), P("lightPos","Light Position",[0.35,0.3]),
  F("highlightSize","Highlight Size (%)",35,5,100), C("highlightColor","Highlight Color","#ffffff"),
  F("rimAmt","Rim Light (%)",10,0,100), C("rimColor","Rim Color","#bcd8ff"),
  F("chromaAmt","Chromatic Fringe (px)",2,0,30), F("magnifySharp","Magnify Sharpen (%)",15,0,100),
  F("shadowAmt","Drop Shadow (%)",0,0,100), F("shadowOffset","Shadow Offset (px)",18,0,120),
  F("shadowBlur","Shadow Blur (px)",24,0,120), F("pulseAmt","Pulse Amount (%)",0,0,100),
  F("pulseSpeed","Pulse Speed (Hz)",1,0,6), F("wobbleAmt","Wobble Amount (%)",0,0,100),
  F("wobbleSpeed","Wobble Speed (Hz)",1.5,0,8), E("blendMode","Blend Mode",BLEND,0),
  F("blendAmt","Blend Amount (%)",100,0,100), B("invertMask","Apply Outside Only",False)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    float pulse = 1.0 + (pulseAmt / 100.0) * 0.25 * sin(t * pulseSpeed * 6.2831853);
    vec2 ctr = center + fx_uv(vec2(centerShiftX, centerShiftY));
    vec2 dPx = fx_px(uv - ctr);
    dPx = fx_rot(dPx, -rotation);
    float wob = 1.0 + (wobbleAmt / 100.0) * 0.12 * sin(atan(dPx.y, dPx.x) * 3.0 + t * wobbleSpeed * 6.2831853);
    vec2 radii = vec2(horizontalRadius, verticalRadius) * pulse * wob;
    vec2 q = dPx / max(radii, vec2(1.0));
    float r = length(q);
    float amt = amount / 100.0 * (pinchMode > 0.5 ? -1.0 : 1.0);
    int fo = int(floor(falloff + 0.5));
    float profile;
    if (fo == 1) profile = clamp(1.0 - r, 0.0, 1.0);
    else if (fo == 2) profile = sqrt(max(1.0 - r * r, 0.0));
    else if (fo == 3) profile = exp(-r * r * 2.2);
    else if (fo == 4) profile = clamp(1.0 / (1.0 + r * r * 3.0), 0.0, 1.0);
    else profile = smoothstep(1.0, 0.0, r);
    profile = pow(clamp(profile, 0.0, 1.0), falloffPower);
    float soft = mix(1.0, smoothstep(1.15, 0.85, r), edgeSoftness / 100.0);
    float mask = profile * soft;
    if (invertMask > 0.5) mask = (1.0 - mask) * smoothstep(0.8, 1.3, r);
    float asym = 1.0 + (asymmetry / 100.0) * q.x * 0.6;
    float scale = 1.0 - amt * 0.72 * mask * asym;
    vec2 local = dPx * scale;
    local = fx_rot(local, radians(twist) * mask);
    local = fx_rot(local, rotation);
    vec2 suv = ctr + fx_uv(local);
    vec4 col = cx_straight(suv);
    if (chromaAmt > 0.01) {
        vec2 coff = fx_uv(normalize(dPx + vec2(0.001)) * chromaAmt * mask);
        col.r = cx_straight(suv + coff).r;
        col.b = cx_straight(suv - coff).b;
    }
    if (magnifySharp > 0.01) {
        vec3 blurC = fx_straight(cx_blur(suv, 3.0)).rgb;
        col.rgb += (col.rgb - blurC) * (magnifySharp / 100.0) * mask;
    }
    // Glass shading from spherical normal.
    vec2 nxy = q * clamp(mask, 0.0, 1.0);
    float nz = sqrt(max(1.0 - dot(nxy, nxy), 0.0));
    vec3 nrm = normalize(vec3(nxy, nz + 0.25));
    vec2 ldir2 = normalize(fx_px(lightPos - ctr) + vec2(0.001));
    vec3 ldir = normalize(vec3(ldir2 * 0.7, 0.75));
    float spec = pow(max(dot(nrm, ldir), 0.0), mix(90.0, 8.0, highlightSize / 100.0));
    col.rgb += highlightColor.rgb * spec * (highlightAmt / 100.0) * smoothstep(1.05, 0.7, r);
    float rim = pow(1.0 - nz, 2.5) * smoothstep(1.1, 0.85, r);
    col.rgb += rimColor.rgb * rim * (rimAmt / 100.0);
    if (shadowAmt > 0.01) {
        vec2 shUv = uv - fx_uv(vec2(shadowOffset, shadowOffset * 1.3));
        vec2 sq = fx_px(shUv - ctr) / max(radii, vec2(1.0));
        float shMask = smoothstep(1.0 + shadowBlur / max(horizontalRadius, 1.0), 0.85, length(sq));
        float under = shMask * (1.0 - smoothstep(1.0, 0.9, r));
        col.rgb *= 1.0 - under * (shadowAmt / 100.0) * 0.7;
        col.a = max(col.a, under * (shadowAmt / 100.0) * 0.6);
    }
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col.rgb, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, col.a, blendAmt / 100.0));
}""",
 [("Gentle Lens",{"amount":28,"highlightAmt":30,"rimAmt":18,"falloff":2}),
  ("Fisheye Pop",{"amount":92,"horizontalRadius":420,"verticalRadius":420,"chromaAmt":7}),
  ("Pinch In",{"pinchMode":True,"amount":70,"falloff":0}),
  ("Wide Oval",{"horizontalRadius":520,"verticalRadius":220,"amount":60,"rotation":0}),
  ("Tall Oval",{"horizontalRadius":220,"verticalRadius":520,"amount":60}),
  ("Glass Bubble",{"amount":45,"highlightAmt":65,"highlightSize":22,"rimAmt":45,"shadowAmt":35}),
  ("Twist Bulge",{"amount":55,"twist":65,"falloff":3}),
  ("Pulsing",{"amount":60,"pulseAmt":70,"pulseSpeed":1.6}),
  ("Wobble Jelly",{"amount":65,"wobbleAmt":75,"wobbleSpeed":2.4,"highlightAmt":35}),
  ("Hard Edge",{"amount":75,"edgeSoftness":0,"falloff":1,"falloffPower":0.7}),
  ("Gaussian Soft",{"amount":80,"falloff":3,"edgeSoftness":80,"horizontalRadius":380,"verticalRadius":380}),
  ("Outside Warp",{"invertMask":True,"amount":65,"horizontalRadius":300,"verticalRadius":300}),
  ("Asymmetric",{"amount":70,"asymmetry":80,"centerShiftX":60,"twist":-30})],
 margin=256)

effect("burnt-film", "BCC Burnt Film", "BCC Transitions",
 "Transition where the image burns away like film in a projector gate: a glowing char edge with smoke, embers and heat distortion reveals the next layer.",
 [F("percentDone","Percent Done (%)",50,0,100), L("revealLayer","Layer to Reveal"),
  P("burnCenter","Burn Center",[0.5,0.5]), E("burnShape","Burn Shape",["Radial","Linear Wipe","Noise Blobs","Edge Inward","Random Spots"],0),
  A("burnAngle","Burn Angle (deg)",0), F("edgeWidth","Char Edge Width (px)",26,2,120),
  F("edgeRoughness","Edge Roughness (%)",55,0,100), F("noiseScale","Noise Scale (px)",90,10,400),
  C("glowColor","Glow Color","#ff7a1a"), C("hotColor","Hot Core Color","#ffd76a"),
  C("charColor","Char Color","#140c06"), F("glowIntensity","Glow Intensity (%)",85,0,250),
  F("smokeAmt","Smoke Amount (%)",35,0,100), F("smokeScale","Smoke Scale (px)",140,20,500),
  F("smokeSpeed","Smoke Speed (x)",1,0,4), F("emberAmt","Ember Amount (%)",40,0,100),
  F("emberSize","Ember Size (px)",3,1,12), F("heatDistort","Heat Distortion (px)",10,0,60),
  F("heatSpeed","Heat Speed (x)",1.4,0,5), F("darkenAhead","Darken Ahead of Burn (%)",45,0,100),
  F("curlAmt","Film Curl (%)",25,0,100), F("ashAmt","Ash Amount (%)",20,0,100),
  C("ashColor","Ash Color","#8a8378"), B("animateAuto","Auto Animate (clip length)",False),
  F("autoDuration","Auto Duration (s)",2.5,0.2,10), E("easing","Easing",["Linear","Smooth","Ease In","Ease Out"],1),
  F("seedOffset","Seed Offset",3,0,99), F("brightnessPeak","Brightness Peak (%)",20,0,150),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100),
  B("reverse","Reverse Direction",False)],
 r"""
vec4 cx_reveal(vec2 uv) {
    if (revealLayer_connected) return fx_straight(textureLod(revealLayer, cx_edge_uv(uv), 0.0));
    vec4 s = cx_straight(uv);
    return vec4(cx_sat(s.rgb, 0.55) * 0.55 + vec3(0.02, 0.015, 0.01), s.a);
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    float p = percentDone / 100.0;
    if (animateAuto > 0.5) p = clamp(aurea.time.x / max(autoDuration, 0.05), 0.0, 1.0);
    if (reverse > 0.5) p = 1.0 - p;
    int ez = int(floor(easing + 0.5));
    if (ez == 1) p = p * p * (3.0 - 2.0 * p);
    else if (ez == 2) p = p * p;
    else if (ez == 3) p = 1.0 - (1.0 - p) * (1.0 - p);
    vec2 px = fx_px(uv);
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 d = uv - burnCenter; d.x *= aspect;
    float field;
    int shape = int(floor(burnShape + 0.5));
    float rough = (fx_fbm(px / max(noiseScale, 5.0) + seedOffset * 13.7, 4) - 0.5) * (edgeRoughness / 100.0) * 0.55;
    if (shape == 1) field = dot(uv - 0.5, fx_dir(burnAngle)) + 0.5;
    else if (shape == 2) field = fx_fbm(px / max(noiseScale, 5.0) + seedOffset * 7.1, 4);
    else if (shape == 3) field = 1.0 - max(abs(uv.x - 0.5), abs(uv.y - 0.5)) * 2.0;
    else if (shape == 4) {
        float best = 8.0;
        for (int i = 0; i < 8; ++i) {
            vec2 sp = fx_hash2(vec2(float(i) * 3.1 + seedOffset, seedOffset));
            best = min(best, length((uv - sp) * vec2(aspect, 1.0)));
        }
        field = best * 1.5;
    } else field = length(d) * 1.35;
    field += rough;
    float thresh = mix(-0.15, 1.25, p);
    float edgePx = max(edgeWidth, 1.0) / max(aurea.region.w, 1.0);
    float burned = smoothstep(thresh, thresh - edgePx, field);
    float edgeBand = smoothstep(edgePx * 2.2, 0.0, abs(field - thresh));
    float hotBand = smoothstep(edgePx * 0.8, 0.0, abs(field - thresh + edgePx * 0.3));
    float ahead = smoothstep(edgePx * 6.0, edgePx, field - thresh) * (1.0 - burned);
    // Heat distortion near the edge.
    vec2 heatOff = vec2(fx_noise(px / 46.0 + vec2(0.0, -t * heatSpeed * 2.2)),
                        fx_noise(px / 46.0 + vec2(31.0, -t * heatSpeed * 1.7))) - 0.5;
    vec2 huv = uv + fx_uv(heatOff * heatDistort * edgeBand);
    vec4 src = cx_straight(huv);
    vec4 rev = cx_reveal(uv);
    vec3 col = mix(src.rgb, rev.rgb, burned);
    float alpha = mix(src.a, rev.a, burned);
    // Curl: bright rim + shadow just ahead of burn.
    float curl = smoothstep(edgePx * 3.0, edgePx * 1.2, field - thresh) * (1.0 - burned);
    col *= 1.0 - ahead * (darkenAhead / 100.0) * 0.75;
    col += vec3(0.35, 0.28, 0.2) * curl * (curlAmt / 100.0);
    col = mix(col, charColor.rgb, edgeBand * 0.85 * (1.0 - hotBand));
    float flicker = 0.8 + 0.4 * fx_noise(vec2(t * 9.0, field * 22.0 + seedOffset));
    col += glowColor.rgb * edgeBand * (glowIntensity / 100.0) * flicker;
    col += hotColor.rgb * hotBand * (glowIntensity / 100.0) * 1.4 * flicker;
    // Smoke drifting up from burned area.
    float smoke = fx_fbm(px / max(smokeScale, 10.0) + vec2(0.0, t * smokeSpeed * 0.35) + seedOffset, 4);
    float smokeMask = smoothstep(0.45, 0.85, smoke) * burned * (smokeAmt / 100.0);
    col = mix(col, vec3(0.16, 0.15, 0.14), smokeMask * 0.65);
    // Ash flecks in burned region.
    float ash = step(0.965, fx_hash(floor(px / 3.0) + seedOffset)) * burned;
    col = mix(col, ashColor.rgb, ash * (ashAmt / 100.0));
    // Embers rising.
    vec2 ep = px / max(emberSize, 1.0);
    vec2 ecell = floor(ep + vec2(0.0, t * 14.0));
    float ember = step(1.0 - emberAmt / 100.0 * 0.06, fx_hash(ecell + seedOffset * 3.3));
    float emberGlow = ember * smoothstep(0.5, 0.0, length(fract(ep + vec2(0.0, t * 14.0)) - 0.5)) * burned;
    col += vec3(1.0, 0.45, 0.1) * emberGlow * 2.2;
    col *= 1.0 + (brightnessPeak / 100.0) * edgeBand;
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, alpha, blendAmt / 100.0));
}""",
 [("Projector Burn",{"percentDone":45,"burnShape":0,"glowIntensity":110,"smokeAmt":45}),
  ("Slow Smolder",{"percentDone":30,"edgeWidth":45,"glowIntensity":55,"darkenAhead":70,"smokeAmt":60}),
  ("Flash Burn",{"percentDone":55,"edgeWidth":14,"glowIntensity":180,"brightnessPeak":60,"emberAmt":70}),
  ("Linear Flame Front",{"percentDone":50,"burnShape":1,"burnAngle":90,"edgeRoughness":75}),
  ("Blob Melt",{"percentDone":50,"burnShape":2,"noiseScale":150,"edgeRoughness":85}),
  ("Edge Inward",{"percentDone":50,"burnShape":3,"curlAmt":55,"smokeAmt":30}),
  ("Random Spots",{"percentDone":50,"burnShape":4,"emberAmt":65,"seedOffset":11}),
  ("Heavy Smoke",{"percentDone":60,"smokeAmt":90,"smokeScale":220,"ashAmt":45}),
  ("Ember Storm",{"percentDone":55,"emberAmt":100,"emberSize":4.5,"heatDistort":22}),
  ("Blue Flame",{"percentDone":50,"glowColor":"#2a7aff","hotColor":"#cfe8ff","charColor":"#05070c"}),
  ("Green Chemical",{"percentDone":50,"glowColor":"#39ff6a","hotColor":"#e2ffd0"}),
  ("Auto Burn",{"animateAuto":True,"autoDuration":3,"percentDone":50}),
  ("Almost Gone",{"percentDone":82,"ashAmt":60,"smokeAmt":55,"glowIntensity":70})],
 margin=128)

effect("cartoon-look", "BCC Cartoon Look", "BCC Art Looks",
 "Rotoscope toon look: edge-preserving smoothing flattens colour into cel regions, posterized shading bands and inked contour lines drawn over the top.",
 [F("soften","Soften (px)",14,0,60), F("softenIterations","Soften Iterations",2,1,5),
  F("rangeSigma","Soften Range (%)",28,2,100), B("linesOn","Lines On",True),
  F("lineThreshold","Line Threshold (%)",18,0,100), F("lineWidth","Line Width (px)",2.2,0.5,10),
  F("lineSoftness","Line Softness (%)",35,0,100), C("lineColor","Line Color","#101010"),
  F("lineOpacity","Line Opacity (%)",90,0,100), E("edgesFrom","Edges From",CHANNEL,0),
  B("contourOn","Contouring On",True), F("contourLevels","Contour Levels",6,2,24),
  F("contourSoftness","Contour Softness (%)",25,0,100), F("saturation","Saturation (%)",25,-100,150),
  F("brightness","Brightness (%)",4,-60,60), F("contrast","Contrast (%)",12,-80,80),
  F("shadowTintAmt","Shadow Tint Amount (%)",12,0,100), C("shadowTint","Shadow Tint","#2a3550"),
  F("highlightTintAmt","Highlight Tint Amount (%)",8,0,100), C("highlightTint","Highlight Tint","#fff2d8"),
  F("detailKeep","Detail Keep (%)",20,0,100), F("preBlur","Pre Blur (px)",2,0,20),
  F("lineBlur","Line Blur (px)",1.2,0,8), F("thicken","Thicken Lines (px)",0,0,6),
  F("halftoneAmt","Halftone Amount (%)",0,0,100), F("halftoneSize","Halftone Size (px)",7,3,30),
  A("halftoneAngle","Halftone Angle (deg)",22), F("paperAmt","Paper Texture (%)",8,0,100),
  F("paperScale","Paper Scale (px)",3,1,20), F("boilAmt","Line Boil Amount (px)",0,0,6),
  F("boilSpeed","Line Boil Speed (fps)",8,1,24), E("viewMode","View",["Result","Lines Only","Matte","Color Only"],0),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec2 boil = vec2(0.0);
    if (boilAmt > 0.01) {
        float fr = floor(t * boilSpeed);
        boil = fx_uv((fx_hash2(vec2(fr, seed)) - 0.5) * boilAmt * 2.0);
    }
    vec2 suv = uv + boil;
    vec4 base = preBlur > 0.5 ? fx_straight(cx_blur(suv, preBlur)) : cx_straight(suv);
    vec4 smoothC = base;
    int iters = int(floor(softenIterations + 0.5));
    for (int i = 0; i < 5; ++i) {
        if (i >= iters) break;
        smoothC = fx_straight(cx_smooth(suv, soften, rangeSigma / 100.0 * 0.9 + 0.03));
    }
    vec3 col = smoothC.rgb;
    col = mix(col, base.rgb, detailKeep / 100.0 * 0.7);
    if (contourOn > 0.5) {
        float lv = max(contourLevels, 2.0);
        vec3 post = cx_posterize(clamp(col, 0.0, 1.0), lv);
        float soft = contourSoftness / 100.0;
        col = mix(post, col, soft * 0.65);
        // Band shading follows luminance steps for a cel feel.
        float luma = fx_luma(col);
        float band = floor(luma * lv + 0.5) / lv;
        col *= mix(1.0, band / max(luma, 0.02), 0.35 * (1.0 - soft));
    }
    col = cx_sat(col, 1.0 + saturation / 100.0);
    col = (col - 0.18) * (1.0 + contrast / 100.0) + 0.18 + brightness / 100.0 * 0.25;
    float l2 = fx_luma(col);
    col = mix(col, shadowTint.rgb * (0.3 + l2), shadowTintAmt / 100.0 * (1.0 - smoothstep(0.05, 0.5, l2)));
    col = mix(col, highlightTint.rgb * max(l2, 0.4), highlightTintAmt / 100.0 * smoothstep(0.55, 1.0, l2));
    if (halftoneAmt > 0.01) {
        vec2 hp = fx_rot(fx_px(uv), halftoneAngle) / max(halftoneSize, 1.0);
        float dotR = length(fract(hp) - 0.5);
        float ink = smoothstep(0.5, 0.32, dotR + (l2 - 0.5) * 0.55);
        col = mix(col, col * ink, halftoneAmt / 100.0 * 0.8);
    }
    float paper = fx_noise(fx_px(uv) / max(paperScale, 0.5) + seed);
    col *= 1.0 + (paper - 0.5) * (paperAmt / 100.0) * 0.35;
    // Ink lines from edge magnitude, widened by sampling offsets.
    float line = 0.0;
    if (linesOn > 0.5) {
        float e0 = cx_edge(suv, lineWidth);
        float e1 = cx_edge(suv + fx_uv(vec2(thicken + lineBlur, 0.0)), lineWidth);
        float e2 = cx_edge(suv - fx_uv(vec2(0.0, thicken + lineBlur)), lineWidth);
        float e = max(e0, max(e1, e2) * 0.85);
        float chanW = 1.0;
        int ef = int(floor(edgesFrom + 0.5));
        if (ef > 0) chanW = 0.5 + cx_chan(base, edgesFrom);
        float th = lineThreshold / 100.0 * 0.55;
        line = smoothstep(th, th + 0.08 + lineSoftness / 100.0 * 0.35, e * chanW);
        col = mix(col, lineColor.rgb, line * lineOpacity / 100.0);
    }
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) col = mix(vec3(1.0), lineColor.rgb, line);
    else if (vm == 2) col = vec3(line);
    float alpha = smoothC.a;
    if (vm == 3) { /* colour only: lines already applied only if on; keep */ }
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, alpha, blendAmt / 100.0));
}""",
 [("Classic Toon",{"soften":18,"contourLevels":5,"lineWidth":3,"saturation":40}),
  ("Graphic Novel",{"halftoneAmt":65,"lineWidth":3.4,"contourLevels":4,"contrast":25,"paperAmt":25}),
  ("Soft Anime",{"soften":22,"rangeSigma":45,"contourLevels":8,"lineOpacity":55,"saturation":18}),
  ("Bold Ink",{"lineWidth":5,"lineThreshold":10,"thicken":2.5,"contourLevels":4}),
  ("No Lines",{"linesOn":False,"soften":20,"contourLevels":7,"saturation":35}),
  ("Poster Flat",{"contourLevels":3,"contourSoftness":0,"soften":26,"saturation":55}),
  ("Muted Roto",{"saturation":-25,"soften":16,"lineOpacity":70,"shadowTintAmt":30}),
  ("Boiling Lines",{"boilAmt":3,"boilSpeed":10,"lineWidth":2.8,"paperAmt":30}),
  ("Warm Cel",{"highlightTintAmt":35,"shadowTintAmt":25,"saturation":30}),
  ("Night Toon",{"shadowTintAmt":55,"shadowTint":"#101a38","brightness":-14,"lineColor":"#05070f"}),
  ("Detail Keep",{"detailKeep":65,"soften":10,"contourLevels":10,"lineThreshold":26}),
  ("Lines Only View",{"viewMode":1,"lineWidth":3}),
  ("Halftone Comic",{"halftoneAmt":85,"halftoneSize":9,"contourLevels":5,"lineWidth":3.2})],
 margin=96)

effect("charcoal-sketch", "BCC Charcoal Sketch", "BCC Art Looks",
 "Charcoal drawing conversion: softened tonal shading, thresholded sketch lines with grainy charcoal texture on tinted paper.",
 [F("soften","Soften (px)",10,0,50), E("lineStyle","Line Style",["Light","Medium","Heavy"],1),
  F("lineThreshold","Line Threshold (%)",22,0,100), F("lineWidth","Line Width (px)",2.4,0.5,10),
  F("boostContrast","Boost Contrast (%)",30,0,100), F("softenDeviation","Soften Max Deviation (%)",40,0,100),
  F("softenIterations","Soften Iterations",2,1,5), F("sensitivity","Sensitivity (%)",55,0,100),
  F("thicken","Thicken (px)",1,0,8), F("lineBlur","Line Blur (px)",1.5,0,10),
  F("medianAmt","Median Amount (%)",25,0,100), F("contractExpand","Contract / Expand (px)",0,-6,6),
  F("fgOpacity","FG Opacity (%)",95,0,100), C("fgColor","FG Color","#17130f"),
  F("bgOpacity","BG Opacity (%)",100,0,100), C("bgColor","BG Color","#efe7d8"),
  B("reverseColors","Reverse Colors",False), F("shadingAmt","Shading Amount (%)",70,0,100),
  F("hatchAmt","Hatching Amount (%)",25,0,100), F("hatchSpacing","Hatch Spacing (px)",9,3,40),
  A("hatchAngle","Hatch Angle (deg)",35), F("charcoalGrain","Charcoal Grain (%)",55,0,100),
  F("grainScale","Grain Scale (px)",2.2,0.5,10), F("paperTexture","Paper Texture (%)",35,0,100),
  F("paperScale","Paper Scale (px)",4,1,24), F("smudgeAmt","Smudge Amount (%)",30,0,100),
  A("smudgeAngle","Smudge Angle (deg)",-20), F("edgeDarken","Edge Darkening (%)",20,0,100),
  E("applyMode","Apply Mode",BLEND,0), F("applyMix","Apply Mix (%)",100,0,100),
  F("temporalAmt","Temporal Smoothing (%)",0,0,100), B("keepColor","Keep Some Color",False),
  F("colorAmt","Color Amount (%)",25,0,100), E("viewMode","View",["Result","Lines Only","Shading Only"],0)],
 r"""
vec4 cx_core(vec2 uv) {
    vec4 src = cx_straight(uv);
    vec4 smoothC = src;
    int iters = int(floor(softenIterations + 0.5));
    for (int i = 0; i < 5; ++i) {
        if (i >= iters) break;
        smoothC = fx_straight(cx_smooth(uv, soften, softenDeviation / 100.0 * 0.8 + 0.04));
    }
    float luma = fx_luma(smoothC.rgb);
    luma = clamp((luma - 0.18) * (1.0 + boostContrast / 100.0) + 0.18, 0.0, 1.0);
    float sens = sensitivity / 100.0;
    float shade = pow(clamp(luma, 0.0, 1.0), mix(1.9, 0.75, sens));
    shade = mix(1.0, shade, shadingAmt / 100.0);
    // Smudge: directional blur of shading.
    if (smudgeAmt > 0.01) {
        vec2 dir = fx_dir(smudgeAngle);
        float acc = 0.0; float wsum = 0.0;
        for (int i = 0; i < 12; ++i) {
            float s = (float(i) / 11.0 - 0.5) * smudgeAmt * 0.35;
            float l = fx_luma(fx_straight(cx_blur(uv + fx_uv(dir * s), soften * 0.6)).rgb);
            float w = exp(-abs(s) * 0.08);
            acc += l * w; wsum += w;
        }
        shade = mix(shade, pow(clamp(acc / max(wsum, 1e-5), 0.0, 1.0), mix(1.9, 0.75, sens)), smudgeAmt / 100.0 * 0.7);
    }
    // Hatching in shadow areas.
    vec2 hp = fx_rot(fx_px(uv), hatchAngle);
    float hatchLine = smoothstep(0.42, 0.5, abs(fract(hp.x / max(hatchSpacing, 1.0)) - 0.5));
    float hatch = hatchLine * smoothstep(0.55, 0.15, shade) * (hatchAmt / 100.0);
    shade *= 1.0 - hatch * 0.55;
    float styleW = lineStyle < 0.5 ? 0.65 : (lineStyle < 1.5 ? 1.0 : 1.7);
    float e = cx_edge(uv, lineWidth * styleW);
    float e2 = cx_edge(uv + fx_uv(vec2(thicken + contractExpand, 0.0)), lineWidth * styleW);
    float e3 = cx_edge(uv - fx_uv(vec2(0.0, thicken - contractExpand)), lineWidth * styleW);
    float edge = max(e, max(e2, e3) * 0.85);
    if (lineBlur > 0.1) edge = mix(edge, cx_edge(uv, lineWidth * styleW + lineBlur), 0.5);
    if (medianAmt > 0.01) {
        float em = cx_edge(uv + fx_uv(vec2(2.0, 2.0)), lineWidth * styleW);
        edge = mix(edge, min(edge, em * 1.25), medianAmt / 100.0);
    }
    float th = lineThreshold / 100.0 * 0.5;
    float line = smoothstep(th, th + 0.22, edge);
    float grain = fx_noise(fx_px(uv) / max(grainScale, 0.5) + seed * 3.1);
    float paper = fx_fbm(fx_px(uv) / max(paperScale, 0.5), 3);
    float tone = shade * (1.0 - line * 0.92);
    tone *= 1.0 - (grain - 0.5) * (charcoalGrain / 100.0) * 0.55 * (1.0 - tone);
    tone *= 1.0 + (paper - 0.5) * (paperTexture / 100.0) * 0.3;
    vec2 vd = uv - 0.5;
    tone *= 1.0 - smoothstep(0.35, 0.85, length(vd)) * (edgeDarken / 100.0) * 0.6;
    if (temporalAmt > 0.01) tone = mix(tone, tone * 0.92 + 0.04, temporalAmt / 100.0 * 0.4);
    vec3 fg = fgColor.rgb; vec3 bg = bgColor.rgb;
    if (reverseColors > 0.5) { vec3 tmp = fg; fg = bg; bg = tmp; }
    vec3 col = mix(fg, bg, clamp(tone, 0.0, 1.0));
    float alpha = mix(fgOpacity / 100.0, bgOpacity / 100.0, clamp(tone, 0.0, 1.0)) * src.a;
    if (keepColor > 0.5) col = mix(col, src.rgb * (0.35 + tone), colorAmt / 100.0);
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) col = mix(bg, fg, line);
    else if (vm == 2) col = mix(fg, bg, clamp(shade, 0.0, 1.0));
    vec3 blended = fx_blend(src.rgb, max(col, vec3(0.0)), applyMode);
    return vec4(mix(src.rgb, blended, applyMix / 100.0), mix(src.a, alpha, applyMix / 100.0));
}""",
 [("Classic Charcoal",{"lineStyle":1,"shadingAmt":75,"charcoalGrain":65}),
  ("Heavy Lines",{"lineStyle":2,"lineWidth":4,"thicken":2.5,"lineThreshold":14}),
  ("Light Sketch",{"lineStyle":0,"lineThreshold":34,"shadingAmt":45,"sensitivity":75}),
  ("High Contrast",{"boostContrast":75,"sensitivity":25,"shadingAmt":90}),
  ("Soft Shading",{"sensitivity":90,"soften":18,"smudgeAmt":60,"lineThreshold":28}),
  ("Cross Hatch",{"hatchAmt":80,"hatchSpacing":7,"shadingAmt":55}),
  ("Sepia Paper",{"bgColor":"#e8d3ac","fgColor":"#3a2412","paperTexture":55}),
  ("White on Black",{"reverseColors":True,"bgColor":"#101010","fgColor":"#f2ead8"}),
  ("Grainy Rough",{"charcoalGrain":95,"grainScale":3.4,"paperTexture":65,"lineBlur":2.5}),
  ("Clean Lines",{"medianAmt":70,"lineThreshold":30,"charcoalGrain":25,"paperTexture":15}),
  ("Color Wash",{"keepColor":True,"colorAmt":45,"shadingAmt":60}),
  ("Smudged",{"smudgeAmt":85,"smudgeAngle":25,"soften":16,"hatchAmt":10}),
  ("Lines Only",{"viewMode":1,"lineWidth":3.2})],
 margin=96)

effect("cross-zoom", "BCC Cross Zoom", "BCC Transitions",
 "Zoom transition: the outgoing shot punches in with radial blur and chromatic split while the reveal shot settles from the opposite zoom, crossing at the midpoint.",
 [F("percentDone","Percent Done (%)",50,0,100), L("revealLayer","Layer to Reveal"),
  P("zoomCenter","Zoom Center",[0.5,0.5]), F("zoomAmount","Zoom Amount (%)",160,0,600),
  E("zoomDirection","Zoom Direction",["Zoom In","Zoom Out","In Then Out","Out Then In"],0),
  F("radialBlur","Radial Blur (px)",46,0,220), F("blurCurve","Blur Curve (%)",55,0,100),
  F("rotationAmt","Rotation (deg)",6,-90,90), F("brightnessPeak","Brightness Peak (%)",30,0,200),
  F("saturationPeak","Saturation Peak (%)",15,-100,150), F("chromaAmt","Chromatic Aberration (px)",9,0,60),
  F("crossfade","Crossfade Softness (%)",55,0,100), F("midpoint","Midpoint (%)",50,10,90),
  F("glowAmt","Glow Amount (%)",25,0,200), F("glowThresh","Glow Threshold (%)",55,0,100),
  C("glowColor","Glow Color","#ffffff"), F("streakAmt","Streak Amount (%)",20,0,100),
  F("vignettePeak","Vignette at Peak (%)",25,0,100), F("shakeAmt","Shake Amount (px)",0,0,40),
  F("shakeSpeed","Shake Speed (Hz)",9,1,30), B("animateAuto","Auto Animate (clip length)",False),
  F("autoDuration","Auto Duration (s)",1.6,0.2,10), E("easing","Easing",["Linear","Smooth","Ease In","Ease Out","Ease In Out"],4),
  F("holdIn","Hold In (%)",0,0,50), F("holdOut","Hold Out (%)",0,0,50),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100),
  B("reverse","Reverse Direction",False), F("centerDriftX","Center Drift X (%)",0,-50,50),
  F("centerDriftY","Center Drift Y (%)",0,-50,50), F("grainAmt","Grain at Peak (%)",0,0,100)],
 r"""
vec4 cx_reveal(vec2 uv) {
    if (revealLayer_connected) return fx_straight(textureLod(revealLayer, cx_edge_uv(uv), 0.0));
    vec4 s = cx_straight(uv);
    return vec4(cx_sat(s.rgb, 1.3) * vec3(1.05, 1.0, 0.92), s.a);
}
vec4 cx_zoom_sample(vec2 uv, vec2 ctr, float zoom, float rot, float blurPx, bool isReveal) {
    vec2 local = fx_rot(uv - ctr, rot) / max(zoom, 0.05);
    vec2 base = ctr + local;
    if (blurPx < 0.5) return isReveal ? cx_reveal(base) : cx_straight(base);
    int taps = cx_taps(); vec4 sum = vec4(0.0); float wsum = 0.0;
    vec2 radial = normalize(uv - ctr + vec2(0.0001));
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float t = float(i) / float(max(taps - 1, 1));
        float s = (t - 0.5) * 2.0;
        vec2 suv = base + fx_uv(radial * s * blurPx) * (0.35 + length(uv - ctr));
        float w = exp(-2.0 * s * s);
        sum += (isReveal ? cx_reveal(suv) : cx_straight(suv)) * w; wsum += w;
    }
    return sum / max(wsum, 1e-5);
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    float p = percentDone / 100.0;
    if (animateAuto > 0.5) p = clamp(aurea.time.x / max(autoDuration, 0.05), 0.0, 1.0);
    if (reverse > 0.5) p = 1.0 - p;
    p = clamp((p - holdIn / 100.0) / max(1.0 - (holdIn + holdOut) / 100.0, 0.05), 0.0, 1.0);
    int ez = int(floor(easing + 0.5));
    if (ez == 1) p = p * p * (3.0 - 2.0 * p);
    else if (ez == 2) p = p * p;
    else if (ez == 3) p = 1.0 - (1.0 - p) * (1.0 - p);
    else if (ez == 4) p = p < 0.5 ? 2.0 * p * p : 1.0 - pow(-2.0 * p + 2.0, 2.0) * 0.5;
    float mid = midpoint / 100.0;
    float bell = exp(-pow((p - mid) / max(0.16 + blurCurve / 260.0, 0.05), 2.0));
    vec2 ctr = zoomCenter + vec2(centerDriftX, centerDriftY) / 100.0 * (p - 0.5);
    if (shakeAmt > 0.01) ctr += fx_uv((fx_hash2(vec2(floor(t * shakeSpeed), seed)) - 0.5) * shakeAmt * bell);
    float zAmt = zoomAmount / 100.0;
    int zd = int(floor(zoomDirection + 0.5));
    float srcZoom; float revZoom;
    if (zd == 1) { srcZoom = 1.0 / (1.0 + zAmt * smoothstep(0.0, mid, p)); revZoom = 1.0 + zAmt * (1.0 - smoothstep(mid, 1.0, p)) * 0.8; }
    else if (zd == 2) { srcZoom = 1.0 + zAmt * bell; revZoom = 1.0 + zAmt * bell * 0.7; }
    else if (zd == 3) { srcZoom = 1.0 / (1.0 + zAmt * bell); revZoom = 1.0 / (1.0 + zAmt * bell * 0.7); }
    else { srcZoom = 1.0 + zAmt * smoothstep(0.0, mid, p); revZoom = 1.0 / (1.0 + zAmt * (1.0 - smoothstep(mid, 1.0, p))); }
    float rot = radians(rotationAmt) * bell;
    vec4 srcC = cx_zoom_sample(uv, ctr, srcZoom, rot, radialBlur * bell, false);
    vec4 revC = cx_zoom_sample(uv, ctr, revZoom, -rot * 0.7, radialBlur * bell * 0.85, true);
    float soft = crossfade / 100.0;
    float mixT = smoothstep(mid - 0.28 * soft - 0.001, mid + 0.28 * soft + 0.001, p);
    vec4 col = mix(srcC, revC, mixT);
    col.rgb *= 1.0 + (brightnessPeak / 100.0) * bell;
    col.rgb = cx_sat(col.rgb, 1.0 + (saturationPeak / 100.0) * bell);
    if (chromaAmt > 0.01 && bell > 0.01) {
        vec2 radial = normalize(uv - ctr + vec2(0.0001));
        vec2 coff = fx_uv(radial * chromaAmt * bell);
        col.r = mix(col.r, cx_straight(uv + coff).r, 0.75);
        col.b = mix(col.b, cx_straight(uv - coff).b, 0.75);
    }
    if (streakAmt > 0.01) {
        vec3 hi = fx_bright(vec4(col.rgb, 1.0), glowThresh / 100.0, 0.3).rgb;
        col.rgb += hi * (streakAmt / 100.0) * bell * 0.8;
    }
    if (glowAmt > 0.01) {
        vec3 hi = fx_bright(vec4(col.rgb, 1.0), glowThresh / 100.0, 0.35).rgb;
        col.rgb += hi * glowColor.rgb * (glowAmt / 100.0) * bell;
    }
    vec2 vd = uv - ctr;
    col.rgb *= 1.0 - smoothstep(0.25, 0.85, length(vd)) * (vignettePeak / 100.0) * bell;
    col.rgb += cx_grain(uv, 1.5, floor(t * 24.0)) * (grainAmt / 100.0) * 0.2 * bell;
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col.rgb, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, col.a, blendAmt / 100.0));
}""",
 [("Punch In",{"percentDone":50,"zoomAmount":240,"radialBlur":70,"brightnessPeak":45}),
  ("Pull Out",{"percentDone":50,"zoomDirection":1,"zoomAmount":200,"radialBlur":60}),
  ("Subtle Cross",{"percentDone":50,"zoomAmount":60,"radialBlur":24,"brightnessPeak":10,"rotationAmt":0}),
  ("Spin Zoom",{"percentDone":50,"rotationAmt":38,"zoomAmount":220,"radialBlur":80}),
  ("Flash Cross",{"percentDone":50,"brightnessPeak":140,"glowAmt":80,"glowThresh":30}),
  ("Chroma Rush",{"percentDone":50,"chromaAmt":34,"saturationPeak":55,"zoomAmount":260}),
  ("Streak Light",{"percentDone":50,"streakAmt":85,"glowAmt":50,"radialBlur":95}),
  ("Shaky Impact",{"percentDone":50,"shakeAmt":22,"zoomAmount":300,"radialBlur":85}),
  ("Auto Whip",{"animateAuto":True,"autoDuration":1.2,"percentDone":50,"zoomAmount":280}),
  ("Off Center",{"percentDone":50,"zoomCenter":[0.3,0.65],"centerDriftX":18,"zoomAmount":210}),
  ("In Then Out",{"percentDone":50,"zoomDirection":2,"zoomAmount":190}),
  ("Desat Peak",{"percentDone":50,"saturationPeak":-90,"brightnessPeak":25}),
  ("Hard Cross",{"percentDone":50,"crossfade":8,"zoomAmount":180,"easing":0})],
 margin=256)

effect("damaged-tv", "BCC Damaged TV", "BCC Film Style",
 "Weak CRT signal: rolling bar, horizontal tearing, static, chroma bleed, scanlines, aperture grille and sync loss wobble.",
 [F("damageAmt","Damage Amount (%)",65,0,100), F("rollSpeed","Roll Speed (x)",0.35,0,3),
  F("rollBarAmt","Roll Bar Amount (%)",45,0,100), F("rollBarWidth","Roll Bar Width (%)",22,2,80),
  F("tearAmt","Horizontal Tear (px)",26,0,160), F("tearFreq","Tear Frequency (%)",45,0,100),
  F("staticAmt","Static Amount (%)",22,0,100), F("staticSize","Static Size (px)",2,0.5,8),
  F("chromaBleed","Chroma Bleed (px)",7,0,40), F("chromaShift","Chroma Shift (px)",4,0,40),
  F("scanlineAmt","Scanline Amount (%)",42,0,100), F("scanlineCount","Scanlines (count)",240,60,720),
  E("maskType","CRT Mask",["None","Aperture Grille","Slot Mask","Shadow Mask"],1),
  F("maskAmt","Mask Amount (%)",35,0,100), F("curvature","Screen Curvature (%)",14,0,60),
  F("vignetteAmt","Vignette Amount (%)",32,0,100), F("brightness","Brightness (%)",6,-60,80),
  F("contrast","Contrast (%)",14,-60,80), F("saturation","Saturation (%)",-12,-100,100),
  F("syncWobble","Sync Wobble (px)",5,0,40), F("syncSpeed","Sync Speed (Hz)",2.2,0,10),
  F("interferenceAmt","Interference Lines (%)",28,0,100), F("interferenceSpeed","Interference Speed (x)",1,0,5),
  F("ghostAmt","Ghost Image (%)",16,0,100), F("ghostOffset","Ghost Offset (px)",26,0,160),
  F("dropoutAmt","Dropout Amount (%)",18,0,100), F("colorDegrade","Degraded Color (%)",30,0,100),
  F("flickerAmt","Flicker Amount (%)",14,0,100), F("flickerSpeed","Flicker Speed (Hz)",11,1,30),
  F("bezelAmt","Bezel Amount (%)",0,0,100), C("bezelColor","Bezel Color","#0a0a0c"),
  F("barrelGlow","Phosphor Glow (%)",18,0,100), E("blendMode","Blend Mode",BLEND,0),
  F("blendAmt","Blend Amount (%)",100,0,100)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    float dmg = damageAmt / 100.0;
    vec2 cuv = uv;
    // Barrel curvature.
    vec2 d = cuv - 0.5;
    cuv = 0.5 + d * (1.0 + dot(d, d) * curvature / 100.0 * 0.9);
    float rollPhase = fract(t * rollSpeed * 0.22 + seed * 0.13);
    float rollDist = abs(fract(cuv.y - rollPhase + 0.5) - 0.5);
    float rollBar = smoothstep(rollBarWidth / 200.0, 0.0, rollDist);
    vec2 suv = cuv;
    suv.y = fract(suv.y + rollBar * 0.012 * dmg);
    // Horizontal tearing bands.
    float band = floor(suv.y * 90.0);
    float tearGate = step(1.0 - tearFreq / 100.0 * 0.35 * dmg, fx_hash(vec2(band, floor(t * 7.0) + seed)));
    float tearOff = (fx_hash(vec2(band * 1.7, floor(t * 7.0) + seed)) - 0.5) * tearAmt * tearGate * dmg;
    suv.x += fx_uv(vec2(tearOff, 0.0)).x;
    suv.x += fx_uv(vec2(sin(suv.y * 140.0 + t * syncSpeed * 6.2831853) * syncWobble * dmg * (0.4 + rollBar), 0.0)).x;
    vec4 src = cx_straight(suv);
    vec3 col = src.rgb;
    // Chroma bleed: horizontally smeared colour, shifted.
    if (chromaBleed > 0.1) {
        vec3 bleed = vec3(0.0); float wsum = 0.0;
        for (int i = 0; i < 9; ++i) {
            float s = (float(i) / 8.0 - 0.5) * chromaBleed * 2.0;
            vec3 smp = cx_straight(suv + fx_uv(vec2(s + chromaShift, 0.0))).rgb;
            float w = exp(-abs(s) * 0.25);
            bleed += smp * w; wsum += w;
        }
        bleed /= max(wsum, 1e-5);
        float luma = fx_luma(col);
        col = mix(col, vec3(luma) + (bleed - vec3(fx_luma(bleed))) * 1.25, clamp(dmg + 0.25, 0.0, 1.0));
    }
    if (ghostAmt > 0.01) {
        vec3 ghost = cx_straight(suv + fx_uv(vec2(ghostOffset, 0.0))).rgb;
        col += ghost * (ghostAmt / 100.0) * 0.45 * dmg;
    }
    col = cx_sat(col, (1.0 + saturation / 100.0) * (1.0 - colorDegrade / 100.0 * dmg * (0.4 + rollBar)));
    col = (col - 0.18) * (1.0 + contrast / 100.0) + 0.18 + brightness / 100.0 * 0.22;
    col *= 1.0 + rollBar * (rollBarAmt / 100.0) * 0.55;
    float interf = smoothstep(0.92, 1.0, sin((cuv.y * 220.0) - t * interferenceSpeed * 26.0)) ;
    col += interf * (interferenceAmt / 100.0) * 0.16 * dmg;
    float scan = 0.5 + 0.5 * sin(cuv.y * scanlineCount * 6.2831853);
    col *= 1.0 - (1.0 - scan) * (scanlineAmt / 100.0) * 0.55;
    int mt = int(floor(maskType + 0.5));
    if (mt > 0 && maskAmt > 0.01) {
        vec2 mp = fx_px(uv);
        vec3 maskC = vec3(1.0);
        if (mt == 1) { float m = mod(mp.x, 3.0); maskC = m < 1.0 ? vec3(1.25, 0.72, 0.72) : (m < 2.0 ? vec3(0.72, 1.25, 0.72) : vec3(0.72, 0.72, 1.25)); }
        else if (mt == 2) { float m = mod(mp.x + mod(floor(mp.y / 3.0), 2.0) * 1.5, 3.0); maskC = m < 1.0 ? vec3(1.2, 0.78, 0.78) : (m < 2.0 ? vec3(0.78, 1.2, 0.78) : vec3(0.78, 0.78, 1.2)); }
        else { vec2 cell = mod(mp, vec2(3.0, 3.0)); float dd = length(cell - 1.5); maskC = vec3(1.18 - dd * 0.22); }
        col *= mix(vec3(1.0), maskC, maskAmt / 100.0);
    }
    float stat = cx_grain(uv, staticSize, floor(t * 30.0));
    col += stat * (staticAmt / 100.0) * 0.35 * (0.35 + dmg);
    float dropBand = step(0.985 - dropoutAmt / 100.0 * 0.05 * dmg, fx_hash(vec2(floor(cuv.y * 160.0), floor(t * 9.0) + seed)));
    col = mix(col, vec3(0.75), dropBand * 0.7);
    col *= 1.0 + (fx_noise(vec2(t * flickerSpeed, seed)) - 0.5) * (flickerAmt / 100.0) * 0.7;
    if (barrelGlow > 0.01) {
        vec3 hi = fx_straight(cx_blur(suv, 10.0)).rgb;
        col += hi * (barrelGlow / 100.0) * 0.35;
    }
    vec2 vd = uv - 0.5; vd.x *= aurea.region.z / max(aurea.region.w, 1.0);
    col *= 1.0 - smoothstep(0.32, 0.92, length(vd)) * (vignetteAmt / 100.0);
    float alpha = src.a;
    if (bezelAmt > 0.01) {
        float bez = smoothstep(0.5, 0.5 - bezelAmt / 100.0 * 0.09, max(abs(uv.x - 0.5), abs(uv.y - 0.5)));
        col = mix(bezelColor.rgb, col, bez);
        alpha = max(alpha, 1.0 - bez);
    }
    if (cuv.x < 0.0 || cuv.x > 1.0 || cuv.y < 0.0 || cuv.y > 1.0) { col = bezelColor.rgb; alpha = max(alpha, bezelAmt / 100.0); }
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, alpha, blendAmt / 100.0));
}""",
 [("Weak Signal",{"damageAmt":80,"staticAmt":40,"tearAmt":45,"rollBarAmt":65}),
  ("Clean CRT",{"damageAmt":18,"staticAmt":4,"tearAmt":4,"scanlineAmt":55,"maskAmt":55,"curvature":22}),
  ("Rolling Bar",{"rollSpeed":0.9,"rollBarAmt":85,"rollBarWidth":34,"damageAmt":70}),
  ("Torn Sync",{"tearAmt":95,"tearFreq":80,"syncWobble":16,"damageAmt":90}),
  ("Static Storm",{"staticAmt":85,"staticSize":3,"colorDegrade":70,"damageAmt":95}),
  ("Chroma Soup",{"chromaBleed":26,"chromaShift":14,"saturation":35,"damageAmt":75}),
  ("Arcade Cabinet",{"curvature":38,"maskType":2,"maskAmt":65,"scanlineCount":224,"bezelAmt":70,"damageAmt":35}),
  ("Shadow Mask TV",{"maskType":3,"maskAmt":60,"scanlineAmt":60,"damageAmt":45}),
  ("Ghost Broadcast",{"ghostAmt":55,"ghostOffset":48,"damageAmt":65}),
  ("Dropout Tape",{"dropoutAmt":80,"interferenceAmt":60,"flickerAmt":35}),
  ("Phosphor Glow",{"barrelGlow":70,"brightness":16,"damageAmt":40,"scanlineAmt":35}),
  ("Barely Working",{"damageAmt":100,"staticAmt":60,"tearAmt":70,"colorDegrade":85,"flickerAmt":50}),
  ("Retro Broadcast",{"damageAmt":50,"saturation":-30,"contrast":22,"vignetteAmt":48,"curvature":20})],
 margin=96)

effect("directional-blur", "BCC Directional Blur", "BCC Blur & Sharpen",
 "Linear motion blur along an angle with per-channel amounts, center offset, edge behaviour and optional glow on highlights.",
 [F("blurLength","Blur Length (px)",42,0,400), A("blurAngle","Blur Angle (deg)",90),
  P("center","Center",[0.5,0.5]), F("centerOffset","Center Offset (%)",0,-100,100),
  E("blurShape","Blur Shape",["Gaussian","Box","Triangle","Exponential"],0),
  F("redAmount","Red Amount (%)",100,0,200), F("greenAmount","Green Amount (%)",100,0,200),
  F("blueAmount","Blue Amount (%)",100,0,200), F("alphaAmount","Alpha Amount (%)",100,0,200),
  F("highlightBoost","Highlight Boost (%)",18,0,200), F("highlightThresh","Highlight Threshold (%)",60,0,100),
  F("gammaCorrect","Gamma Correction",1.6,0.4,3), B("premultiply","Premultiply Handling",True),
  F("falloff","Falloff (%)",50,0,100), F("streakAmt","Streak Amount (%)",12,0,100),
  C("streakColor","Streak Color","#ffffff"), F("chromaShift","Chromatic Shift (px)",0,0,40),
  F("vignetteProtect","Center Protection (%)",0,0,100), F("protectRadius","Protection Radius (%)",35,5,100),
  F("edgeFeather","Protection Feather (%)",40,0,100), F("motionTrail","Motion Trail (%)",0,0,100),
  F("trailDecay","Trail Decay (%)",60,0,100), F("noiseAmt","Noise Amount (%)",0,0,100),
  F("saturation","Saturation (%)",0,-100,100), F("brightness","Brightness (%)",0,-60,80),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100),
  B("wrapEdges","Wrap Edges",False), F("lengthAnim","Length Animation (%)",0,0,100),
  F("angleAnim","Angle Animation (deg/s)",0,-90,90), F("sharpenAfter","Sharpen After (%)",0,0,100)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    float len = blurLength * (1.0 + (lengthAnim / 100.0) * 0.6 * sin(t * 2.2));
    vec2 dir = fx_dir(blurAngle + radians(angleAnim) * t);
    vec2 ctrOff = dir * (centerOffset / 100.0) * len * 0.5;
    int taps = cx_taps();
    int shape = int(floor(blurShape + 0.5));
    vec3 chanAmt = vec3(redAmount, greenAmount, blueAmount) / 100.0;
    vec4 sum = vec4(0.0); float wsum = 0.0;
    vec3 hiSum = vec3(0.0);
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float s = float(i) / float(max(taps - 1, 1)) * 2.0 - 1.0;
        float w;
        if (shape == 1) w = 1.0;
        else if (shape == 2) w = 1.0 - abs(s);
        else if (shape == 3) w = exp(-abs(s) * mix(1.0, 4.0, falloff / 100.0));
        else w = exp(-s * s * mix(1.2, 4.5, falloff / 100.0));
        if (motionTrail > 0.01) w *= mix(1.0, pow(trailDecay / 100.0, (s + 1.0) * 2.0), motionTrail / 100.0);
        vec2 baseOff = dir * s * len * 0.5 + ctrOff;
        vec3 rgb;
        rgb.r = cx_straight(uv + fx_uv(baseOff * chanAmt.r + dir * chromaShift)).r;
        rgb.g = cx_straight(uv + fx_uv(baseOff * chanAmt.g)).g;
        rgb.b = cx_straight(uv + fx_uv(baseOff * chanAmt.b - dir * chromaShift)).b;
        float a = cx_straight(uv + fx_uv(baseOff * (alphaAmount / 100.0))).a;
        if (wrapEdges > 0.5) {
            vec2 wuv = fract(uv + fx_uv(baseOff));
            rgb = cx_straight(wuv).rgb; a = cx_straight(wuv).a;
        }
        vec3 lin = pow(max(rgb, vec3(0.0)), vec3(gammaCorrect));
        if (premultiply > 0.5) lin *= a;
        sum += vec4(lin, a) * w; wsum += w;
        hiSum += fx_bright(vec4(rgb, 1.0), highlightThresh / 100.0, 0.3).rgb * w;
    }
    vec4 col = sum / max(wsum, 1e-5);
    vec3 rgb = pow(max(col.rgb, vec3(0.0)), vec3(1.0 / max(gammaCorrect, 0.1)));
    if (premultiply > 0.5 && col.a > 0.001) rgb /= max(col.a, 0.35);
    rgb += (hiSum / max(wsum, 1e-5)) * (highlightBoost / 100.0) * 0.6;
    rgb += streakColor.rgb * fx_luma(hiSum / max(wsum, 1e-5)) * (streakAmt / 100.0);
    rgb = cx_sat(rgb, 1.0 + saturation / 100.0) * (1.0 + brightness / 100.0);
    rgb += cx_grain(uv, 1.5, floor(t * 24.0)) * (noiseAmt / 100.0) * 0.15;
    if (sharpenAfter > 0.01) {
        vec3 blurC = fx_straight(cx_blur(uv, 2.5)).rgb;
        rgb += (rgb - blurC) * (sharpenAfter / 100.0);
    }
    float alpha = clamp(col.a, 0.0, 1.0);
    if (vignetteProtect > 0.01) {
        float dist = length((uv - center) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0));
        float protect = smoothstep(protectRadius / 100.0, protectRadius / 100.0 * (1.0 - edgeFeather / 130.0), dist);
        vec4 orig0 = cx_straight(uv);
        rgb = mix(rgb, orig0.rgb, protect * vignetteProtect / 100.0);
        alpha = mix(alpha, orig0.a, protect * vignetteProtect / 100.0);
    }
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(rgb, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, alpha, blendAmt / 100.0));
}""",
 [("Speed Lines H",{"blurLength":130,"blurAngle":90,"highlightBoost":35}),
  ("Vertical Smear",{"blurLength":110,"blurAngle":0}),
  ("Diagonal Rush",{"blurLength":160,"blurAngle":45,"chromaShift":8,"streakAmt":35}),
  ("Subtle Motion",{"blurLength":22,"blurAngle":90,"highlightBoost":5}),
  ("Box Streak",{"blurShape":1,"blurLength":150,"blurAngle":90}),
  ("Trail Decay",{"motionTrail":85,"trailDecay":45,"blurLength":180,"centerOffset":-60}),
  ("RGB Split Blur",{"redAmount":150,"greenAmount":100,"blueAmount":55,"blurLength":120,"chromaShift":12}),
  ("Center Sharp",{"vignetteProtect":90,"protectRadius":38,"blurLength":140}),
  ("Glow Streaks",{"highlightBoost":90,"streakAmt":65,"blurLength":170,"highlightThresh":40}),
  ("Exponential Fade",{"blurShape":3,"falloff":80,"blurLength":200}),
  ("Animated Sweep",{"lengthAnim":80,"angleAnim":14,"blurLength":110}),
  ("Noisy Film Blur",{"noiseAmt":40,"blurLength":85,"saturation":-25}),
  ("Extreme Whip",{"blurLength":340,"blurAngle":90,"highlightBoost":50,"chromaShift":16})],
 margin=256)

effect("displacement-map", "BCC Displacement Map", "BCC Warp",
 "Displaces pixels by a map layer or procedural field with per-channel control, edge handling, chromatic split and optional normal shading.",
 [L("mapLayer","Displacement Map Layer"), F("horizontalDisp","Horizontal Displacement (px)",60,-400,400),
  F("verticalDisp","Vertical Displacement (px)",60,-400,400), E("mapChannelX","Map Channel X",CHANNEL,1),
  E("mapChannelY","Map Channel Y",CHANNEL,2), F("mapBlur","Map Blur (px)",6,0,60),
  F("mapContrast","Map Contrast (%)",0,-80,150), F("mapOffset","Map Offset (%)",50,0,100),
  B("invertX","Invert X",False), B("invertY","Invert Y",False),
  E("mapSource","Map Source",["Layer / Self","Noise","Voronoi","Waves","Gradient"],0),
  F("noiseScale","Noise Scale (px)",120,10,600), F("noiseOctaves","Noise Octaves",4,1,7),
  A("dispAngle","Displacement Angle (deg)",0),
  F("chromaAmt","Chromatic Split (px)",3,0,40), F("edgeProtect","Edge Protection (%)",20,0,100),
  F("lumaProtect","Luma Protection (%)",0,0,100), F("alphaDisp","Alpha Displacement (%)",60,0,100),
  F("normalShade","Normal Shading (%)",12,0,100), P("lightPos","Light Position",[0.35,0.3]),
  C("shadeColor","Shade Color","#ffffff"), F("detailKeep","Detail Keep (%)",15,0,100),
  F("scaleMap","Map Scale (%)",100,10,400), P("mapCenter","Map Center",[0.5,0.5]),
  A("mapRotation","Map Rotation (deg)",0), F("wrapAmt","Wrap Amount (%)",0,0,100),
  E("viewMode","View",["Result","Map Only","Displacement Field"],0),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100),
  F("softenResult","Soften Result (px)",0,0,30), F("sharpenResult","Sharpen Result (%)",10,0,100)],
 r"""
vec2 cx_map(vec2 uv) {
    float t = cx_time() * animSpeed;
    vec2 muv = mapCenter + fx_rot(uv - mapCenter, -mapRotation) / max(scaleMap / 100.0, 0.05);
    int ms = int(floor(mapSource + 0.5));
    vec2 field;
    if (ms == 1) {
        vec2 px = fx_px(muv) / max(noiseScale, 5.0);
        field = vec2(fx_fbm(px + vec2(t * 0.23, seed), int(noiseOctaves)),
                     fx_fbm(px + vec2(47.0 - t * 0.19, seed * 2.0), int(noiseOctaves)));
    } else if (ms == 2) {
        vec2 id; float edge;
        float f1 = fx_voronoi(fx_px(muv) / max(noiseScale, 5.0) + vec2(t * 0.1), id, edge);
        field = vec2(fract(id.x * 0.37 + f1), fract(id.y * 0.53 + edge));
    } else if (ms == 3) {
        vec2 px = fx_px(muv);
        field = vec2(0.5 + 0.5 * sin(px.y / max(noiseScale, 5.0) * 6.2831853 + t * 2.0),
                     0.5 + 0.5 * cos(px.x / max(noiseScale, 5.0) * 6.2831853 - t * 1.7));
    } else if (ms == 4) {
        field = muv;
    } else {
        vec4 m;
        if (mapLayer_connected) m = fx_straight(textureLod(mapLayer, cx_edge_uv(muv), 0.0));
        else m = mapBlur > 0.5 ? fx_straight(cx_blur(muv, mapBlur)) : cx_straight(muv);
        field = vec2(cx_chan(m, mapChannelX), cx_chan(m, mapChannelY));
    }
    field = (field - mapOffset / 100.0) * (1.0 + mapContrast / 100.0);
    if (invertX > 0.5) field.x = -field.x;
    if (invertY > 0.5) field.y = -field.y;
    return field;
}
vec4 cx_core(vec2 uv) {
    vec2 field = cx_map(uv);
    vec2 disp = field * vec2(horizontalDisp, verticalDisp) * 2.0;
    disp = fx_rot(disp, dispAngle);
    float edgeW = 1.0;
    if (edgeProtect > 0.01) edgeW *= 1.0 - clamp(cx_edge(uv, 2.0) * 2.2, 0.0, 1.0) * edgeProtect / 100.0;
    if (lumaProtect > 0.01) edgeW *= 1.0 - fx_luma(cx_straight(uv).rgb) * lumaProtect / 100.0;
    disp *= edgeW;
    vec2 suv = uv + fx_uv(disp);
    if (wrapAmt > 0.01) suv = mix(suv, fract(suv), wrapAmt / 100.0);
    vec4 col = softenResult > 0.5 ? fx_straight(cx_blur(suv, softenResult)) : cx_straight(suv);
    if (chromaAmt > 0.01) {
        vec2 coff = fx_uv(normalize(disp + vec2(0.001)) * chromaAmt);
        col.r = cx_straight(suv + coff).r;
        col.b = cx_straight(suv - coff).b;
    }
    col.a = mix(cx_straight(uv).a, col.a, alphaDisp / 100.0);
    vec4 orig = cx_straight(uv);
    col.rgb = mix(col.rgb, orig.rgb, detailKeep / 100.0 * 0.55);
    if (sharpenResult > 0.01) {
        vec3 blurC = fx_straight(cx_blur(suv, 2.5)).rgb;
        col.rgb += (col.rgb - blurC) * sharpenResult / 100.0;
    }
    if (normalShade > 0.01) {
        vec2 g = cx_grad(uv, 3.0);
        vec3 nrm = normalize(vec3(-field.x * 2.2 - g.x, -field.y * 2.2 - g.y, 1.0));
        vec3 ldir = normalize(vec3(fx_px(lightPos - uv) / 300.0, 0.8));
        float diff = max(dot(nrm, ldir), 0.0);
        col.rgb *= mix(1.0, 0.55 + diff * 0.85, normalShade / 100.0);
        col.rgb += shadeColor.rgb * pow(diff, 6.0) * (normalShade / 100.0) * 0.18;
    }
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) col = vec4(vec3(field * 0.5 + 0.5, 0.5), 1.0);
    else if (vm == 2) col = vec4(0.5 + disp / 220.0, 0.5, 1.0);
    vec3 blended = fx_blend(orig.rgb, max(col.rgb, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, col.a, blendAmt / 100.0));
}""",
 [("Liquid Noise",{"mapSource":1,"horizontalDisp":85,"verticalDisp":85,"noiseScale":150,"animSpeed":0.7}),
  ("Self Warp",{"mapSource":0,"horizontalDisp":70,"verticalDisp":45,"mapBlur":10}),
  ("Voronoi Shatter",{"mapSource":2,"horizontalDisp":95,"verticalDisp":95,"noiseScale":85,"chromaAmt":9}),
  ("Wave Refraction",{"mapSource":3,"horizontalDisp":38,"verticalDisp":38,"noiseScale":64,"animSpeed":1.1}),
  ("Glass Blocks",{"mapSource":2,"noiseScale":46,"horizontalDisp":60,"verticalDisp":60,"normalShade":45}),
  ("Subtle Heat",{"mapSource":1,"horizontalDisp":18,"verticalDisp":26,"noiseScale":90,"animSpeed":1.6}),
  ("Extreme Melt",{"mapSource":1,"horizontalDisp":190,"verticalDisp":150,"noiseScale":210,"chromaAmt":14}),
  ("Horizontal Only",{"mapSource":1,"horizontalDisp":130,"verticalDisp":0}),
  ("Vertical Drip",{"mapSource":1,"horizontalDisp":8,"verticalDisp":150,"noiseScale":70}),
  ("Chroma Glitch",{"mapSource":2,"chromaAmt":26,"horizontalDisp":80,"verticalDisp":30}),
  ("Map View",{"viewMode":1,"mapSource":1}),
  ("Protected Edges",{"mapSource":1,"edgeProtect":85,"horizontalDisp":90,"verticalDisp":90}),
  ("Rotated Field",{"mapSource":1,"mapRotation":40,"dispAngle":25,"horizontalDisp":95,"verticalDisp":95})],
 margin=256)

effect("film-damage", "BCC Film Damage", "BCC Film Style",
 "Old film stock damage: scratches, hair and fibres, dirt and dust spots, water stains, gate weave shake and projector flicker over a tinted grade.",
 [B("colorOn","Color On",True), F("brightness","Brightness (%)",2,-60,80),
  F("contrast","Contrast (%)",16,-60,80), F("saturation","Saturation (%)",-28,-100,100),
  C("tintColor","Tint Color","#c8a878"), F("tintAmount","Tint Amount (%)",22,0,100),
  B("flickerOn","Flicker On",True), F("flickerAmount","Flicker Amount (%)",26,0,100),
  F("flickerSpeed","Flicker Speed (Hz)",9,1,30), B("brightnessClamp","Brightness Clamp",True),
  B("shakeOn","Shake On",True), F("shakeX","Shake X (px)",4,0,40),
  F("shakeY","Shake Y (px)",6,0,40), E("edgeType","Edge Type",["Mirror Edge","Black Edge","Smear Edge","Transparent"],0),
  B("scratchesOn","Scratches On",True), F("scratchAmount","Scratch Amount (%)",45,0,100),
  F("scratchWidth","Scratch Width (px)",1.6,0.5,8), F("scratchBrightness","Scratch Brightness (%)",65,0,150),
  C("scratchColor","Scratch Color","#f5eedd"), F("scratchSpeed","Scratch Speed (x)",1,0,5),
  B("hairOn","Hair On",True), F("hairAmount","Hair Amount (%)",30,0,100),
  F("hairThickness","Hair Thickness (px)",2,0.5,8), C("hairColor","Hair Color","#120d08"),
  B("dirtOn","Dirt On",True), F("dirtAmount","Dirt Amount (%)",42,0,100),
  F("dirtSize","Dirt Size (px)",7,1,40), C("dirtColor","Dirt Color","#1c150e"),
  F("dustAmount","Dust Amount (%)",30,0,100), F("waterSpotAmt","Water Spots (%)",14,0,100),
  F("grainAmount","Grain Amount (%)",38,0,100), F("grainSize","Grain Size (px)",1.8,0.5,8),
  F("vignetteAmt","Vignette Amount (%)",34,0,100), F("fadeAmt","Fade Amount (%)",10,0,70),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec2 suv = uv;
    if (shakeOn > 0.5) {
        float fr = floor(t * 18.0);
        vec2 sh = (fx_hash2(vec2(fr, seed)) - 0.5) * vec2(shakeX, shakeY) * 2.0;
        sh += vec2(sin(t * 7.3), cos(t * 5.9)) * vec2(shakeX, shakeY) * 0.22;
        suv += fx_uv(sh);
    }
    vec4 src;
    int et = int(floor(edgeType + 0.5));
    if (et == 0) { vec2 w = mod(suv, vec2(2.0)); suv = mix(w, vec2(2.0) - w, step(vec2(1.0), w)); src = cx_straight(suv); }
    else if (et == 2) src = cx_straight(clamp(suv, vec2(0.001), vec2(0.999)));
    else { src = cx_straight(suv); if (suv.x < 0.0 || suv.x > 1.0 || suv.y < 0.0 || suv.y > 1.0) { src.rgb = vec3(0.0); if (et == 3) src.a = 0.0; } }
    vec3 col = src.rgb;
    if (colorOn > 0.5) {
        col = cx_sat(col, 1.0 + saturation / 100.0);
        col = (col - 0.18) * (1.0 + contrast / 100.0) + 0.18 + brightness / 100.0 * 0.22;
        float luma = fx_luma(col);
        col = mix(col, tintColor.rgb * (0.25 + luma * 1.15), tintAmount / 100.0 * 0.75);
    }
    col = mix(col, col * (1.0 - fadeAmt / 180.0) + fadeAmt / 220.0, fadeAmt / 100.0);
    if (flickerOn > 0.5) {
        float fl = fx_noise(vec2(t * flickerSpeed, seed * 7.0)) - 0.5;
        if (brightnessClamp > 0.5) fl = clamp(fl, -0.22, 0.22);
        col *= 1.0 + fl * (flickerAmount / 100.0) * 1.5;
    }
    vec2 px = fx_px(uv);
    if (scratchesOn > 0.5) {
        float fr = floor(t * 12.0 * max(scratchSpeed, 0.05));
        for (int i = 0; i < 7; ++i) {
            float fi = float(i);
            float gate = step(1.0 - scratchAmount / 100.0 * 0.85, fx_hash(vec2(fi * 3.7 + seed, floor(fr / 6.0))));
            float sx = fx_hash(vec2(fi * 9.1 + seed, floor(fr / 6.0))) * aurea.region.z;
            float wob = sin(uv.y * 26.0 + fi * 7.0 + t * 3.0) * 2.2;
            float line = smoothstep(scratchWidth * 1.6, scratchWidth * 0.35, abs(px.x - sx - wob));
            float dash = step(0.25, fx_noise(vec2(uv.y * 34.0 + fi * 19.0, fr * 0.13)));
            col = mix(col, scratchColor.rgb * (scratchBrightness / 100.0), line * gate * dash * 0.85);
        }
    }
    if (hairOn > 0.5) {
        float fr = floor(t * 8.0);
        for (int i = 0; i < 5; ++i) {
            float fi = float(i);
            float gate = step(1.0 - hairAmount / 100.0 * 0.8, fx_hash(vec2(fi * 5.3 + seed, fr)));
            vec2 hp = fx_hash2(vec2(fi * 11.0 + seed, fr)) * aurea.region.zw;
            vec2 rel = px - hp;
            float curve = sin(rel.x * 0.02 + fi * 9.0) * 26.0 + rel.x * rel.x * 0.0016 * (fi - 2.0);
            float hair = smoothstep(hairThickness * 1.7, hairThickness * 0.4, abs(rel.y - curve));
            hair *= smoothstep(260.0, 90.0, abs(rel.x));
            col = mix(col, hairColor.rgb, hair * gate * 0.9);
        }
    }
    if (dirtOn > 0.5) {
        float fr = floor(t * 10.0);
        vec2 cell = floor(px / max(dirtSize, 1.0));
        float h = fx_hash(cell + vec2(seed + fr * 0.37, fr * 0.71));
        float spot = step(1.0 - dirtAmount / 100.0 * 0.055, h);
        float shape = smoothstep(0.5, 0.18, length(fract(px / max(dirtSize, 1.0)) - 0.5));
        col = mix(col, dirtColor.rgb, spot * shape * 0.88);
        vec2 cell2 = floor(px / max(dirtSize * 0.45, 1.0));
        float dust = step(1.0 - dustAmount / 100.0 * 0.03, fx_hash(cell2 + vec2(fr, seed)));
        col = mix(col, vec3(0.85, 0.8, 0.7), dust * 0.55);
        float stain = fx_fbm(px / 190.0 + seed * 3.0, 3);
        float water = smoothstep(0.62, 0.78, stain) * (waterSpotAmt / 100.0);
        col = mix(col, col * 1.25 + vec3(0.04, 0.035, 0.02), water * 0.7);
    }
    float g = cx_grain(uv, grainSize, floor(t * 24.0));
    col += g * (grainAmount / 100.0) * 0.2;
    vec2 vd = uv - 0.5; vd.x *= aurea.region.z / max(aurea.region.w, 1.0);
    col *= 1.0 - smoothstep(0.3, 0.95, length(vd)) * (vignetteAmt / 100.0);
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, src.a, blendAmt / 100.0));
}""",
 [("Archive 1920s",{"saturation":-85,"tintAmount":45,"scratchAmount":75,"hairAmount":55,"flickerAmount":45,"shakeY":12}),
  ("Light Wear",{"scratchAmount":18,"dirtAmount":16,"grainAmount":22,"flickerAmount":10,"shakeX":2,"shakeY":3}),
  ("Heavy Damage",{"scratchAmount":95,"dirtAmount":85,"hairAmount":80,"grainAmount":70,"vignetteAmt":55}),
  ("Sepia Reel",{"tintColor":"#d8a860","tintAmount":60,"saturation":-70,"fadeAmt":22}),
  ("Noir Print",{"saturation":-100,"contrast":38,"tintAmount":8,"vignetteAmt":60,"grainAmount":55}),
  ("Projector Flicker",{"flickerAmount":80,"flickerSpeed":14,"shakeY":16,"brightnessClamp":False}),
  ("Scratch Fest",{"scratchAmount":100,"scratchWidth":2.6,"scratchBrightness":110,"hairAmount":20}),
  ("Dusty Attic",{"dustAmount":85,"dirtAmount":70,"waterSpotAmt":55,"fadeAmt":30}),
  ("Clean Restoration",{"scratchAmount":6,"dirtAmount":5,"hairAmount":4,"grainAmount":14,"flickerAmount":5,"saturation":-8}),
  ("Gate Weave",{"shakeX":14,"shakeY":20,"edgeType":1,"flickerAmount":30}),
  ("Water Damaged",{"waterSpotAmt":90,"dirtAmount":60,"tintAmount":40,"fadeAmt":26}),
  ("Hair in Gate",{"hairAmount":95,"hairThickness":3.2,"scratchAmount":25}),
  ("Faded Color",{"fadeAmt":48,"saturation":-45,"tintAmount":30,"grainAmount":45})],
 margin=96)

effect("film-dissolve", "BCC Film Dissolve", "BCC Transitions",
 "Optical dissolve through film grain and exposure bloom: highlights burn through first as the reveal layer prints in with gate weave and flicker.",
 [F("percentDone","Percent Done (%)",50,0,100), L("revealLayer","Layer to Reveal"),
  F("exposurePeak","Exposure Peak (stops)",1.1,0,4), F("grainAmount","Grain Amount (%)",42,0,100),
  F("grainSize","Grain Size (px)",1.9,0.5,8), F("softness","Dissolve Softness (%)",55,0,100),
  E("dissolveMode","Dissolve Mode",["Exposure","Luma","Grain Threshold","Radial","Noise"],0),
  P("center","Center",[0.5,0.5]), F("noiseScale","Noise Scale (px)",110,10,500),
  F("bloomAmt","Bloom Amount (%)",35,0,200), F("bloomRadius","Bloom Radius (px)",36,2,160),
  F("bloomThresh","Bloom Threshold (%)",52,0,100), C("bloomColor","Bloom Color","#ffe6c4"),
  F("halationAmt","Halation Amount (%)",22,0,100), C("halationColor","Halation Color","#ff4a1e"),
  F("gateWeave","Gate Weave (px)",3,0,30), F("flickerAmt","Flicker Amount (%)",16,0,100),
  F("flickerSpeed","Flicker Speed (Hz)",10,1,30), F("scratchAmt","Scratch Amount (%)",12,0,100),
  F("dustAmt","Dust Amount (%)",14,0,100), F("vignettePeak","Vignette at Peak (%)",28,0,100),
  F("saturationPeak","Saturation Peak (%)",-18,-100,100), F("temperaturePeak","Temperature Peak (%)",18,-100,100),
  B("animateAuto","Auto Animate (clip length)",False), F("autoDuration","Auto Duration (s)",2.2,0.2,10),
  E("easing","Easing",["Linear","Smooth","Ease In","Ease Out"],1),
  F("midpoint","Midpoint (%)",50,10,90), E("blendMode","Blend Mode",BLEND,0),
  F("blendAmt","Blend Amount (%)",100,0,100), B("reverse","Reverse Direction",False),
  F("fadeColorAmt","Fade Color Amount (%)",0,0,100), C("fadeColor","Fade Color","#f4ead2")],
 r"""
vec4 cx_reveal(vec2 uv) {
    if (revealLayer_connected) return fx_straight(textureLod(revealLayer, cx_edge_uv(uv), 0.0));
    vec4 s = cx_straight(uv);
    return vec4(cx_sat(s.rgb, 0.7) * vec3(0.92, 0.98, 1.08), s.a);
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    float p = percentDone / 100.0;
    if (animateAuto > 0.5) p = clamp(aurea.time.x / max(autoDuration, 0.05), 0.0, 1.0);
    if (reverse > 0.5) p = 1.0 - p;
    int ez = int(floor(easing + 0.5));
    if (ez == 1) p = p * p * (3.0 - 2.0 * p);
    else if (ez == 2) p = p * p;
    else if (ez == 3) p = 1.0 - (1.0 - p) * (1.0 - p);
    float mid = midpoint / 100.0;
    float bell = exp(-pow((p - mid) / 0.24, 2.0));
    vec2 weave = (fx_hash2(vec2(floor(t * 16.0), seed)) - 0.5) * gateWeave * bell;
    vec2 suv = uv + fx_uv(weave);
    vec4 src = cx_straight(suv);
    vec4 rev = cx_reveal(suv);
    float soft = softness / 100.0;
    int dm = int(floor(dissolveMode + 0.5));
    float field;
    if (dm == 1) field = fx_luma(src.rgb);
    else if (dm == 2) field = fx_hash(floor(fx_px(uv) / max(grainSize, 0.5)) + seed);
    else if (dm == 3) { vec2 d = uv - center; d.x *= aurea.region.z / max(aurea.region.w, 1.0); field = 1.0 - length(d) * 1.3; }
    else if (dm == 4) field = fx_fbm(fx_px(uv) / max(noiseScale, 5.0) + seed, 4);
    else field = fx_luma(src.rgb) * 0.75 + fx_hash(floor(fx_px(uv) / max(grainSize, 0.5)) + seed) * 0.25;
    float thresh = mix(1.25, -0.25, p);
    float mixT = smoothstep(thresh + soft * 0.55, thresh - soft * 0.55, field);
    mixT = mix(smoothstep(mid - 0.3, mid + 0.3, p), mixT, 0.72);
    vec3 col = mix(src.rgb, rev.rgb, mixT);
    float alpha = mix(src.a, rev.a, mixT);
    float exposure = pow(2.0, exposurePeak * bell);
    col *= exposure;
    col = col / (col + 0.32) * 1.32;
    if (fadeColorAmt > 0.01) col = mix(col, fadeColor.rgb, fadeColorAmt / 100.0 * bell * 0.8);
    if (bloomAmt > 0.01) {
        vec3 hi = fx_straight(cx_blur(suv, bloomRadius)).rgb;
        col += fx_bright(vec4(hi, 1.0), bloomThresh / 100.0, 0.3).rgb * bloomColor.rgb * (bloomAmt / 100.0) * (0.35 + bell);
    }
    if (halationAmt > 0.01) {
        vec3 hi = fx_straight(cx_blur(suv, bloomRadius * 0.55)).rgb;
        float hiW = smoothstep(0.5, 1.0, fx_luma(hi));
        col += halationColor.rgb * hiW * (halationAmt / 100.0) * bell * 0.7;
    }
    col = cx_sat(col, 1.0 + (saturationPeak / 100.0) * bell);
    col.r *= 1.0 + temperaturePeak / 100.0 * bell * 0.25;
    col.b *= 1.0 - temperaturePeak / 100.0 * bell * 0.25;
    col *= 1.0 + (fx_noise(vec2(t * flickerSpeed, seed)) - 0.5) * (flickerAmt / 100.0) * bell;
    float g = cx_grain(uv, grainSize, floor(t * 24.0));
    col += g * (grainAmount / 100.0) * 0.22 * (0.4 + bell);
    if (scratchAmt > 0.01) {
        float sx = fx_hash(vec2(seed, floor(t * 3.0))) * aurea.region.z;
        float line = smoothstep(2.2, 0.6, abs(fx_px(uv).x - sx));
        col = mix(col, vec3(0.9, 0.86, 0.78), line * (scratchAmt / 100.0) * bell);
    }
    if (dustAmt > 0.01) {
        vec2 cell = floor(fx_px(uv) / 5.0);
        float dust = step(1.0 - dustAmt / 100.0 * 0.04, fx_hash(cell + vec2(floor(t * 10.0), seed)));
        col = mix(col, vec3(0.08), dust * bell * 0.8);
    }
    vec2 vd = uv - 0.5;
    col *= 1.0 - smoothstep(0.3, 0.9, length(vd)) * (vignettePeak / 100.0) * bell;
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, alpha, blendAmt / 100.0));
}""",
 [("Optical Print",{"percentDone":50,"exposurePeak":1.4,"bloomAmt":55,"grainAmount":50}),
  ("Grain Threshold",{"percentDone":50,"dissolveMode":2,"grainAmount":70,"softness":30}),
  ("Luma Burn Through",{"percentDone":50,"dissolveMode":1,"exposurePeak":1.8,"halationAmt":45}),
  ("Radial Iris",{"percentDone":50,"dissolveMode":3,"bloomAmt":45}),
  ("Noise Melt",{"percentDone":50,"dissolveMode":4,"noiseScale":160,"softness":70}),
  ("White Fade",{"percentDone":50,"fadeColorAmt":85,"exposurePeak":2.2,"saturationPeak":-60}),
  ("Warm Memory",{"percentDone":50,"temperaturePeak":55,"bloomColor":"#ffd9a0","grainAmount":55,"vignettePeak":45}),
  ("Cold Print",{"percentDone":50,"temperaturePeak":-50,"saturationPeak":-35}),
  ("Heavy Grain",{"percentDone":50,"grainAmount":95,"grainSize":2.8,"scratchAmt":40,"dustAmt":45}),
  ("Subtle Dissolve",{"percentDone":50,"exposurePeak":0.4,"grainAmount":18,"bloomAmt":12,"softness":85}),
  ("Auto Optical",{"animateAuto":True,"autoDuration":2.8,"percentDone":50}),
  ("Gate Weave",{"percentDone":50,"gateWeave":14,"flickerAmt":45,"scratchAmt":30}),
  ("Halation Bloom",{"percentDone":50,"halationAmt":80,"bloomAmt":70,"bloomRadius":55})],
 margin=192)

GLOW_HELPER = r"""
vec3 cx_glow_pyramid(vec2 uv, float thresh, float soft, float r1, float r2, float r3, vec3 w) {
    vec3 acc = vec3(0.0);
    vec3 b1 = fx_bright(vec4(fx_straight(cx_blur(uv, r1)).rgb, 1.0), thresh, soft).rgb;
    vec3 b2 = fx_bright(vec4(fx_straight(cx_blur(uv, r2)).rgb, 1.0), thresh, soft).rgb;
    vec3 b3 = fx_bright(vec4(fx_straight(cx_blur(uv, r3)).rgb, 1.0), thresh, soft).rgb;
    return b1 * w.x + b2 * w.y + b3 * w.z;
}
"""

effect("film-glow", "BCC Film Glow", "BCC Film Style",
 "Photochemical glow: highlights bleed through emulsion layers with warm halation, diffusion softness and filmic highlight rolloff.",
 [F("glowAmount","Glow Amount (%)",65,0,250), F("threshold","Threshold (%)",42,0,100),
  F("thresholdSoft","Threshold Softness (%)",45,0,100), F("radius","Glow Radius (px)",42,2,240),
  F("radiusSpread","Radius Spread (%)",60,0,100), C("glowColor","Glow Color","#ffd9b0"),
  F("colorizeAmt","Colorize Amount (%)",35,0,100), F("halationAmt","Halation Amount (%)",30,0,100),
  C("halationColor","Halation Color","#ff3d14"), F("halationRadius","Halation Radius (px)",26,2,160),
  F("diffusion","Diffusion (%)",28,0,100), F("diffusionRadius","Diffusion Radius (px)",9,0,60),
  F("highlightRolloff","Highlight Rolloff (%)",45,0,100), F("blackLift","Black Lift (%)",6,0,60),
  F("saturation","Saturation (%)",8,-100,100), F("warmth","Warmth (%)",18,-100,100),
  F("shadowGlow","Glow in Shadows (%)",12,0,100), F("grainAmount","Grain Amount (%)",16,0,100),
  F("grainSize","Grain Size (px)",1.7,0.5,8), F("vignetteAmt","Vignette Amount (%)",18,0,100),
  E("blendMode","Blend Mode",BLEND,3), F("blendAmt","Blend Amount (%)",100,0,100),
  F("sourceOpacity","Source Opacity (%)",100,0,100), B("glowOnly","Glow Only View",False),
  F("flickerAmt","Flicker Amount (%)",0,0,100), F("flickerSpeed","Flicker Speed (Hz)",8,1,30),
  F("detailKeep","Detail Keep (%)",35,0,100), F("contrast","Contrast (%)",6,-60,80),
  F("brightness","Brightness (%)",2,-60,80), F("chromaGlow","Chromatic Glow (px)",0,0,40)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    vec3 base = src.rgb;
    if (diffusion > 0.01) {
        vec3 soft = fx_straight(cx_blur(uv, diffusionRadius)).rgb;
        base = mix(base, soft, diffusion / 100.0 * 0.75);
        base = mix(base, src.rgb, detailKeep / 100.0 * 0.5);
    }
    float spread = radiusSpread / 100.0;
    vec3 glow = cx_glow_pyramid(uv, threshold / 100.0, thresholdSoft / 100.0 * 0.7 + 0.03,
        radius * mix(0.35, 0.18, spread), radius, radius * mix(1.5, 2.6, spread),
        vec3(0.55, 0.85, 0.6));
    vec3 glowTinted = mix(glow, glow * glowColor.rgb * 1.6, colorizeAmt / 100.0);
    float flick = 1.0 + (fx_noise(vec2(t * flickerSpeed, seed)) - 0.5) * flickerAmt / 100.0;
    glowTinted *= (glowAmount / 100.0) * flick;
    if (chromaGlow > 0.01) {
        vec2 coff = fx_uv(vec2(chromaGlow, 0.0));
        glowTinted.r += fx_bright(vec4(fx_straight(cx_blur(uv + coff, radius)).rgb, 1.0), threshold / 100.0, 0.3).r * glowAmount / 200.0;
        glowTinted.b += fx_bright(vec4(fx_straight(cx_blur(uv - coff, radius)).rgb, 1.0), threshold / 100.0, 0.3).b * glowAmount / 200.0;
    }
    vec3 col = base * (sourceOpacity / 100.0);
    col = fx_blend(col, clamp(col + glowTinted, 0.0, 3.0), blendMode);
    col = mix(base, col, blendAmt / 100.0);
    if (halationAmt > 0.01) {
        vec3 hi = fx_straight(cx_blur(uv, halationRadius)).rgb;
        float hiW = smoothstep(threshold / 100.0, 1.0, fx_luma(hi));
        float core = smoothstep(0.75, 1.0, fx_luma(src.rgb));
        col += halationColor.rgb * hiW * (1.0 - core * 0.75) * (halationAmt / 100.0) * 0.65;
    }
    float luma = fx_luma(col);
    col += vec3(blackLift / 100.0 * 0.12) * (1.0 - luma);
    col += glowTinted * (shadowGlow / 100.0) * (1.0 - smoothstep(0.0, 0.45, luma));
    float roll = highlightRolloff / 100.0;
    col = mix(col, col / (col + mix(0.85, 0.3, roll)) * mix(1.18, 1.3, roll), roll);
    col = cx_sat(col, 1.0 + saturation / 100.0);
    col.r *= 1.0 + warmth / 100.0 * 0.16; col.b *= 1.0 - warmth / 100.0 * 0.16;
    col = (col - 0.18) * (1.0 + contrast / 100.0) + 0.18 + brightness / 100.0 * 0.2;
    col += cx_grain(uv, grainSize, floor(t * 24.0)) * (grainAmount / 100.0) * 0.16;
    vec2 vd = uv - 0.5; vd.x *= aurea.region.z / max(aurea.region.w, 1.0);
    col *= 1.0 - smoothstep(0.32, 0.95, length(vd)) * (vignetteAmt / 100.0);
    if (glowOnly > 0.5) col = glowTinted;
    return vec4(max(col, vec3(0.0)), src.a);
}""",
 [("Classic Film Glow",{"glowAmount":85,"radius":55,"threshold":35,"halationAmt":40}),
  ("Dreamy Diffusion",{"diffusion":70,"diffusionRadius":16,"glowAmount":70,"threshold":30,"detailKeep":15}),
  ("Warm Halation",{"halationAmt":85,"halationRadius":42,"warmth":45,"glowColor":"#ffc490"}),
  ("Cool Moon Glow",{"glowColor":"#a8c8ff","colorizeAmt":65,"warmth":-45,"threshold":38}),
  ("Subtle Bloom",{"glowAmount":30,"radius":30,"threshold":58,"diffusion":12}),
  ("Blown Highlights",{"glowAmount":160,"threshold":22,"radius":85,"highlightRolloff":75,"brightness":10}),
  ("Vintage Print",{"grainAmount":45,"blackLift":22,"vignetteAmt":42,"saturation":-18,"warmth":30}),
  ("Neon Bleed",{"glowAmount":130,"colorizeAmt":80,"glowColor":"#ff4ad8","chromaGlow":14,"threshold":32}),
  ("Golden Hour",{"glowColor":"#ffb050","colorizeAmt":70,"warmth":65,"halationAmt":55}),
  ("Flickering Projector",{"flickerAmt":55,"flickerSpeed":11,"grainAmount":40,"glowAmount":75}),
  ("Glow Only",{"glowOnly":True,"glowAmount":110,"radius":60}),
  ("Shadow Bloom",{"shadowGlow":75,"threshold":25,"glowAmount":95,"blackLift":18}),
  ("Clean Commercial",{"glowAmount":45,"radius":36,"threshold":52,"diffusion":18,"detailKeep":60})],
 margin=320, extra=GLOW_HELPER)

effect("glow", "BCC Glow", "BCC Lights",
 "Multi-scale highlight glow with threshold shaping, per-channel control, glow colour, streak option and alpha-aware compositing.",
 [F("glowAmount","Glow Amount (%)",70,0,300), F("threshold","Threshold (%)",45,0,100),
  F("thresholdSoft","Threshold Softness (%)",40,0,100), F("radius","Glow Radius (px)",38,2,260),
  F("radiusSpread","Radius Spread (%)",55,0,100), C("glowColor","Glow Color","#ffffff"),
  F("colorizeAmt","Colorize Amount (%)",18,0,100), F("redAmount","Red Amount (%)",100,0,200),
  F("greenAmount","Green Amount (%)",100,0,200), F("blueAmount","Blue Amount (%)",100,0,200),
  E("glowShape","Glow Shape",["Round","Horizontal Streak","Vertical Streak","Cross","Diamond"],0),
  F("streakLength","Streak Length (px)",90,0,400), F("streakAmt","Streak Amount (%)",35,0,100),
  A("streakAngle","Streak Angle (deg)",90), F("sourceOpacity","Source Opacity (%)",100,0,100),
  F("glowOpacity","Glow Opacity (%)",100,0,100), E("blendMode","Blend Mode",BLEND,1),
  F("blendAmt","Blend Amount (%)",100,0,100), B("glowOnly","Glow Only View",False),
  F("alphaGlow","Alpha Glow (%)",25,0,100), F("highlightRolloff","Highlight Rolloff (%)",30,0,100),
  F("saturation","Saturation (%)",5,-100,100), F("warmth","Warmth (%)",0,-100,100),
  F("flickerAmt","Flicker Amount (%)",0,0,100), F("flickerSpeed","Flicker Speed (Hz)",7,1,30),
  F("pulseAmt","Pulse Amount (%)",0,0,100), F("pulseSpeed","Pulse Speed (Hz)",1.2,0,6),
  F("detailKeep","Detail Keep (%)",45,0,100), F("diffusion","Diffusion (%)",10,0,100),
  F("diffusionRadius","Diffusion Radius (px)",7,0,50), F("chromaGlow","Chromatic Glow (px)",0,0,40)],
 r"""
vec3 cx_streak(vec2 uv, vec2 dir, float len, float thresh) {
    int taps = cx_taps(); vec3 sum = vec3(0.0); float wsum = 0.0;
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float s = float(i) / float(max(taps - 1, 1)) * 2.0 - 1.0;
        vec3 smp = fx_straight(cx_blur(uv + fx_uv(dir * s * len), 4.0)).rgb;
        float w = exp(-abs(s) * 2.6);
        sum += fx_bright(vec4(smp, 1.0), thresh, 0.3).rgb * w; wsum += w;
    }
    return sum / max(wsum, 1e-5);
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    vec3 base = src.rgb;
    if (diffusion > 0.01) base = mix(base, fx_straight(cx_blur(uv, diffusionRadius)).rgb, diffusion / 100.0 * 0.7);
    base = mix(base, src.rgb, detailKeep / 100.0 * 0.45);
    float spread = radiusSpread / 100.0;
    float pulse = 1.0 + (pulseAmt / 100.0) * 0.35 * sin(t * pulseSpeed * 6.2831853);
    float flick = 1.0 + (fx_noise(vec2(t * flickerSpeed, seed)) - 0.5) * flickerAmt / 100.0;
    vec3 glow = cx_glow_pyramid(uv, threshold / 100.0, thresholdSoft / 100.0 * 0.7 + 0.03,
        radius * mix(0.35, 0.16, spread), radius, radius * mix(1.5, 2.8, spread), vec3(0.55, 0.9, 0.65));
    int shape = int(floor(glowShape + 0.5));
    if (shape > 0 && streakAmt > 0.01) {
        vec2 dir = fx_dir(streakAngle);
        if (shape == 1) dir = vec2(1.0, 0.0);
        if (shape == 2) dir = vec2(0.0, 1.0);
        vec3 st = cx_streak(uv, dir, streakLength, threshold / 100.0);
        if (shape == 3) st += cx_streak(uv, vec2(-dir.y, dir.x), streakLength, threshold / 100.0);
        if (shape == 4) st += cx_streak(uv, fx_rot(dir, 1.5707963), streakLength * 0.6, threshold / 100.0);
        glow += st * (streakAmt / 100.0) * 1.6;
    }
    glow *= vec3(redAmount, greenAmount, blueAmount) / 100.0;
    glow = mix(glow, glow * glowColor.rgb * 1.7, colorizeAmt / 100.0);
    glow *= (glowAmount / 100.0) * (glowOpacity / 100.0) * pulse * flick;
    if (chromaGlow > 0.01) {
        vec2 coff = fx_uv(vec2(chromaGlow, 0.0));
        glow.r += fx_bright(vec4(fx_straight(cx_blur(uv + coff, radius)).rgb, 1.0), threshold / 100.0, 0.3).r * glowAmount / 220.0;
        glow.b += fx_bright(vec4(fx_straight(cx_blur(uv - coff, radius)).rgb, 1.0), threshold / 100.0, 0.3).b * glowAmount / 220.0;
    }
    vec3 col = fx_blend(base * (sourceOpacity / 100.0), clamp(base + glow, 0.0, 3.5), blendMode);
    col = mix(base, col, blendAmt / 100.0);
    float roll = highlightRolloff / 100.0;
    col = mix(col, col / (col + mix(0.9, 0.32, roll)) * mix(1.16, 1.32, roll), roll);
    col = cx_sat(col, 1.0 + saturation / 100.0);
    col.r *= 1.0 + warmth / 100.0 * 0.15; col.b *= 1.0 - warmth / 100.0 * 0.15;
    float alpha = src.a;
    if (alphaGlow > 0.01) {
        float aBlur = fx_straight(cx_blur(uv, radius)).a;
        alpha = max(alpha, aBlur * (alphaGlow / 100.0) * clamp(fx_luma(glow) * 2.0, 0.0, 1.0));
    }
    if (glowOnly > 0.5) { col = glow; alpha = clamp(fx_luma(glow) * 1.6, 0.0, 1.0); }
    return vec4(max(col, vec3(0.0)), alpha);
}""",
 [("Soft Bloom",{"glowAmount":85,"radius":52,"threshold":38}),
  ("Anamorphic Streak",{"glowShape":1,"streakLength":220,"streakAmt":80,"glowAmount":70,"glowColor":"#7ab8ff","colorizeAmt":55}),
  ("Cross Star",{"glowShape":3,"streakLength":150,"streakAmt":70,"glowAmount":65}),
  ("Neon Glow",{"glowAmount":150,"threshold":28,"colorizeAmt":75,"glowColor":"#ff2ad4","radius":64}),
  ("Warm Candle",{"glowColor":"#ffb060","colorizeAmt":65,"flickerAmt":45,"glowAmount":95,"warmth":40}),
  ("Pulsing Energy",{"pulseAmt":75,"pulseSpeed":1.8,"glowAmount":120,"threshold":34}),
  ("Subtle Highlight",{"glowAmount":32,"threshold":62,"radius":28}),
  ("Blown Out",{"glowAmount":240,"threshold":18,"radius":110,"highlightRolloff":70}),
  ("Cool Sci-Fi",{"glowColor":"#4ad8ff","colorizeAmt":70,"chromaGlow":12,"glowAmount":115}),
  ("Golden Glow",{"glowColor":"#ffc040","colorizeAmt":72,"warmth":55,"glowAmount":105}),
  ("Vertical Streak",{"glowShape":2,"streakLength":190,"streakAmt":75}),
  ("Glow Only",{"glowOnly":True,"glowAmount":130,"radius":70}),
  ("RGB Channel Glow",{"redAmount":160,"greenAmount":80,"blueAmount":150,"glowAmount":110})],
 margin=384, extra=GLOW_HELPER)

effect("glow-alpha-edge", "BCC Glow Alpha Edge", "BCC Lights",
 "Glow that hugs the alpha matte edge: light spills from the silhouette rim with inner/outer falloff, edge colour and travelling energy.",
 [F("glowAmount","Glow Amount (%)",80,0,300), F("edgeWidth","Edge Width (px)",16,1,120),
  F("outerGlow","Outer Glow (px)",42,0,240), F("innerGlow","Inner Glow (px)",18,0,160),
  C("edgeColor","Edge Color","#7ac8ff"), F("colorizeAmt","Colorize Amount (%)",55,0,100),
  F("threshold","Alpha Threshold (%)",45,0,100), F("softness","Edge Softness (%)",40,0,100),
  E("edgeSource","Edge Source",["Alpha","Luma","Red","Green","Blue"],0),
  F("sourceOpacity","Source Opacity (%)",100,0,100), F("fillAmt","Fill Amount (%)",0,0,100),
  C("fillColor","Fill Color","#0a1420"), F("travelAmt","Travelling Energy (%)",0,0,100),
  F("travelSpeed","Travel Speed (x)",1,0,5), F("travelScale","Travel Scale (px)",120,20,500),
  F("flickerAmt","Flicker Amount (%)",0,0,100), F("flickerSpeed","Flicker Speed (Hz)",9,1,30),
  F("pulseAmt","Pulse Amount (%)",0,0,100), F("pulseSpeed","Pulse Speed (Hz)",1.4,0,6),
  E("blendMode","Blend Mode",BLEND,1), F("blendAmt","Blend Amount (%)",100,0,100),
  B("edgeOnly","Edge Only View",False), F("chromaEdge","Chromatic Edge (px)",0,0,40),
  F("highlightBoost","Highlight Boost (%)",20,0,200), F("highlightThresh","Highlight Threshold (%)",60,0,100),
  F("saturation","Saturation (%)",5,-100,100), F("warmth","Warmth (%)",0,-100,100),
  F("shadowAmt","Drop Shadow (%)",0,0,100), F("shadowOffset","Shadow Offset (px)",16,0,100),
  F("shadowBlur","Shadow Blur (px)",22,0,120), F("detailKeep","Detail Keep (%)",50,0,100),
  F("diffusion","Diffusion (%)",8,0,100)],
 r"""
float cx_mask(vec2 uv, float radius) {
    vec4 s = radius > 0.5 ? fx_straight(cx_blur(uv, radius)) : cx_straight(uv);
    int es = int(floor(edgeSource + 0.5));
    if (es == 1) return fx_luma(s.rgb);
    if (es == 2) return s.r; if (es == 3) return s.g; if (es == 4) return s.b;
    return s.a;
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    float m0 = cx_mask(uv, 0.0);
    float mEdge = cx_mask(uv, edgeWidth);
    float mOuter = cx_mask(uv, outerGlow);
    float mInner = cx_mask(uv, innerGlow);
    float th = threshold / 100.0;
    float soft = softness / 100.0 * 0.45 + 0.02;
    float inside = smoothstep(th - soft, th + soft, m0);
    float edgeBand = clamp(mEdge * (1.0 - inside) * 2.4 + (1.0 - mEdge) * inside * 1.6, 0.0, 1.0);
    float outer = clamp(mOuter - inside, 0.0, 1.0);
    float inner = clamp(inside - mInner, 0.0, 1.0) * inside;
    float energy = edgeBand * 1.25 + outer * 0.85 + inner * 0.55;
    if (travelAmt > 0.01) {
        float wave = 0.5 + 0.5 * sin((fx_px(uv).x + fx_px(uv).y) / max(travelScale, 5.0) * 6.2831853 - t * travelSpeed * 4.0);
        energy *= mix(1.0, 0.35 + wave * 1.3, travelAmt / 100.0);
    }
    float pulse = 1.0 + (pulseAmt / 100.0) * 0.4 * sin(t * pulseSpeed * 6.2831853);
    float flick = 1.0 + (fx_noise(vec2(t * flickerSpeed, seed)) - 0.5) * flickerAmt / 100.0;
    vec3 glowCol = mix(src.rgb + vec3(0.25), edgeColor.rgb * 1.7, colorizeAmt / 100.0);
    vec3 glow = glowCol * energy * (glowAmount / 100.0) * pulse * flick;
    if (chromaEdge > 0.01) {
        vec2 coff = fx_uv(vec2(chromaEdge, 0.0));
        glow.r += cx_mask(uv + coff, edgeWidth) * (1.0 - inside) * glowAmount / 160.0;
        glow.b += cx_mask(uv - coff, edgeWidth) * (1.0 - inside) * glowAmount / 160.0;
    }
    vec3 base = src.rgb;
    if (diffusion > 0.01) base = mix(base, fx_straight(cx_blur(uv, 7.0)).rgb, diffusion / 100.0 * 0.65);
    base = mix(base, src.rgb, detailKeep / 100.0 * 0.4);
    if (fillAmt > 0.01) base = mix(base, fillColor.rgb, fillAmt / 100.0 * inside);
    if (shadowAmt > 0.01) {
        float sh = cx_mask(uv - fx_uv(vec2(shadowOffset, shadowOffset * 1.25)), shadowBlur);
        base *= 1.0 - clamp(sh - inside, 0.0, 1.0) * (shadowAmt / 100.0) * 0.8;
    }
    vec3 col = fx_blend(base * (sourceOpacity / 100.0), clamp(base + glow, 0.0, 3.5), blendMode);
    col = mix(base, col, blendAmt / 100.0);
    if (highlightBoost > 0.01) {
        vec3 hi = fx_bright(vec4(src.rgb, 1.0), highlightThresh / 100.0, 0.3).rgb;
        col += hi * (highlightBoost / 100.0) * inside * 0.7;
    }
    col = cx_sat(col, 1.0 + saturation / 100.0);
    col.r *= 1.0 + warmth / 100.0 * 0.15; col.b *= 1.0 - warmth / 100.0 * 0.15;
    float alpha = max(src.a, clamp(energy * glowAmount / 130.0, 0.0, 1.0));
    if (edgeOnly > 0.5) { col = glow; alpha = clamp(energy * 1.4, 0.0, 1.0); }
    return vec4(max(col, vec3(0.0)), alpha);
}""",
 [("Neon Rim",{"glowAmount":130,"edgeColor":"#22d8ff","colorizeAmt":85,"outerGlow":65}),
  ("Warm Outline",{"edgeColor":"#ffb050","glowAmount":105,"warmth":35,"innerGlow":30}),
  ("Tight Edge",{"edgeWidth":7,"outerGlow":18,"innerGlow":8,"glowAmount":95}),
  ("Big Aura",{"outerGlow":150,"edgeWidth":34,"glowAmount":90,"softness":75}),
  ("Travelling Energy",{"travelAmt":85,"travelSpeed":1.6,"glowAmount":135,"edgeColor":"#4affc8"}),
  ("Pulsing Rim",{"pulseAmt":80,"pulseSpeed":1.8,"glowAmount":125,"edgeColor":"#ff4ad8"}),
  ("Silhouette Fill",{"fillAmt":88,"fillColor":"#050a14","glowAmount":140,"edgeColor":"#ffffff"}),
  ("Flicker Neon",{"flickerAmt":65,"glowAmount":145,"edgeColor":"#ffe14a","colorizeAmt":90}),
  ("Chroma Edge",{"chromaEdge":16,"glowAmount":110,"colorizeAmt":35}),
  ("Inner Glow Only",{"outerGlow":4,"innerGlow":70,"glowAmount":95,"edgeColor":"#a8e0ff"}),
  ("Shadow + Rim",{"shadowAmt":65,"glowAmount":100,"edgeColor":"#7ac8ff"}),
  ("Edge Only",{"edgeOnly":True,"glowAmount":150,"outerGlow":70}),
  ("Luma Edge",{"edgeSource":1,"threshold":55,"glowAmount":105,"edgeColor":"#ffd76a"})],
 margin=320)

effect("film-grain", "BCC Film Grain", "BCC Film Style",
 "Emulsion grain with per-channel amount and size, monochromatic option, grain softness and shadow/highlight weighting like real film stock.",
 [F("redAmount","Red Amount (%)",42,0,150), F("greenAmount","Green Amount (%)",38,0,150),
  F("blueAmount","Blue Amount (%)",48,0,150), F("redSize","Red Grain Size (px)",1.7,0.5,8),
  F("greenSize","Green Grain Size (px)",1.6,0.5,8), F("blueSize","Blue Grain Size (px)",1.9,0.5,8),
  B("monochromatic","Monochromatic",False), E("blurQuality","Blur Quality",["Pyramid","Pyramid Smoother","Gaussian Low","Gaussian Medium","Gaussian High"],2),
  F("grainSoftness","Grain Softness (%)",30,0,100), F("shadowWeight","Grain in Shadows (%)",65,0,100),
  F("highlightWeight","Grain in Highlights (%)",35,0,100), F("midtoneWeight","Grain in Midtones (%)",80,0,100),
  E("grainType","Grain Type",["Film Emulsion","Gaussian Noise","Clumped","Fine Sand","Coarse Crystals"],0),
  F("clumpAmt","Clump Amount (%)",25,0,100), F("clumpScale","Clump Scale (px)",26,4,120),
  F("brightness","Brightness (%)",0,-60,80), F("contrast","Contrast (%)",8,-60,80),
  F("saturation","Saturation (%)",-6,-100,100), F("fadeAmt","Fade Amount (%)",0,0,60),
  F("vignetteAmt","Vignette Amount (%)",14,0,100), F("halationAmt","Halation Amount (%)",8,0,100),
  C("halationColor","Halation Color","#ff4a1e"), F("flickerAmt","Flicker Amount (%)",4,0,100),
  F("flickerSpeed","Flicker Speed (Hz)",10,1,30), F("gateWeave","Gate Weave (px)",1.5,0,30),
  F("dustAmt","Dust Amount (%)",6,0,100), F("scratchAmt","Scratch Amount (%)",4,0,100),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100),
  F("frameRate","Grain Frame Rate (fps)",24,4,60), F("detailKeep","Detail Keep (%)",40,0,100)],
 r"""
float cx_channel_grain(vec2 uv, float size, float frame, float chanSeed) {
    vec2 px = fx_px(uv);
    float g = cx_grain(uv, size, frame + chanSeed * 13.7);
    int gt = int(floor(grainType + 0.5));
    if (gt == 1) g = (fx_hash(floor(px / max(size, 0.5)) + vec2(frame, chanSeed)) +
                      fx_hash(floor(px / max(size, 0.5)) + vec2(frame + 40.0, chanSeed))) - 1.0;
    else if (gt == 2) {
        float clump = fx_fbm(px / max(clumpScale, 2.0) + vec2(frame * 0.31, chanSeed), 3);
        g *= mix(1.0, smoothstep(0.25, 0.85, clump) * 1.7, clumpAmt / 100.0);
    } else if (gt == 3) g = cx_grain(uv, size * 0.55, frame + chanSeed) * 0.8;
    else if (gt == 4) {
        float cell = fx_hash(floor(px / max(size * 2.2, 1.0)) + vec2(frame, chanSeed));
        g = (cell * 2.0 - 1.0) * step(0.55, cell);
    }
    if (grainSoftness > 0.01) {
        float g2 = cx_grain(uv + fx_uv(vec2(size, 0.0)), size, frame + chanSeed * 13.7);
        g = mix(g, (g + g2) * 0.62, grainSoftness / 100.0);
    }
    int bq = int(floor(blurQuality + 0.5));
    g *= bq == 0 ? 0.82 : (bq == 1 ? 0.9 : (bq == 2 ? 1.0 : (bq == 3 ? 1.05 : 1.1)));
    return g;
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec2 weave = (fx_hash2(vec2(floor(t * 16.0), seed)) - 0.5) * gateWeave;
    vec4 src = cx_straight(uv + fx_uv(weave));
    vec3 col = src.rgb;
    col = cx_sat(col, 1.0 + saturation / 100.0);
    col = (col - 0.18) * (1.0 + contrast / 100.0) + 0.18 + brightness / 100.0 * 0.2;
    col = mix(col, col * (1.0 - fadeAmt / 180.0) + fadeAmt / 220.0, fadeAmt / 100.0);
    if (halationAmt > 0.01) {
        vec3 hi = fx_straight(cx_blur(uv, 22.0)).rgb;
        col += halationColor.rgb * smoothstep(0.55, 1.0, fx_luma(hi)) * (halationAmt / 100.0) * 0.5;
    }
    float frame = floor(t * frameRate);
    float luma = fx_luma(col);
    float weight = mix(shadowWeight, highlightWeight, smoothstep(0.15, 0.85, luma)) / 100.0;
    weight = max(weight, (midtoneWeight / 100.0) * (1.0 - abs(luma * 2.0 - 1.0)));
    vec3 grain;
    grain.r = cx_channel_grain(uv, redSize, frame, 1.0) * redAmount / 100.0;
    grain.g = cx_channel_grain(uv, greenSize, frame, 2.0) * greenAmount / 100.0;
    grain.b = cx_channel_grain(uv, blueSize, frame, 3.0) * blueAmount / 100.0;
    if (monochromatic > 0.5) grain = vec3(fx_luma(grain * 2.2));
    col += grain * weight * 0.34;
    col = mix(col, src.rgb + grain * weight * 0.34, detailKeep / 100.0 * 0.35);
    col *= 1.0 + (fx_noise(vec2(t * flickerSpeed, seed)) - 0.5) * (flickerAmt / 100.0) * 0.6;
    if (dustAmt > 0.01) {
        vec2 cell = floor(fx_px(uv) / 4.0);
        float dust = step(1.0 - dustAmt / 100.0 * 0.035, fx_hash(cell + vec2(floor(t * 10.0), seed)));
        col = mix(col, vec3(0.85, 0.82, 0.75), dust * 0.6);
    }
    if (scratchAmt > 0.01) {
        float sx = fx_hash(vec2(seed, floor(t * 2.5))) * aurea.region.z;
        float line = smoothstep(2.0, 0.6, abs(fx_px(uv).x - sx));
        col = mix(col, vec3(0.9, 0.87, 0.8), line * (scratchAmt / 100.0) * 0.8);
    }
    vec2 vd = uv - 0.5; vd.x *= aurea.region.z / max(aurea.region.w, 1.0);
    col *= 1.0 - smoothstep(0.32, 0.95, length(vd)) * (vignetteAmt / 100.0);
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, src.a, blendAmt / 100.0));
}""",
 [("35mm Fine",{"redAmount":34,"greenAmount":30,"blueAmount":40,"redSize":1.4,"greenSize":1.3,"blueSize":1.6}),
  ("16mm Coarse",{"redAmount":75,"greenAmount":68,"blueAmount":85,"redSize":2.6,"blueSize":3.0,"grainType":2,"clumpAmt":55}),
  ("Super 8",{"redAmount":95,"greenAmount":88,"blueAmount":105,"grainType":4,"vignetteAmt":45,"gateWeave":6,"flickerAmt":22}),
  ("Monochrome Grain",{"monochromatic":True,"redAmount":60,"greenAmount":60,"blueAmount":60,"saturation":-70}),
  ("Shadow Grain",{"shadowWeight":100,"highlightWeight":8,"midtoneWeight":55,"redAmount":70,"blueAmount":85}),
  ("Highlight Grain",{"highlightWeight":95,"shadowWeight":15,"redAmount":65,"greenAmount":60,"blueAmount":70}),
  ("Clean Digital",{"redAmount":14,"greenAmount":12,"blueAmount":16,"grainSoftness":60,"detailKeep":75}),
  ("Blue Channel Heavy",{"blueAmount":130,"blueSize":2.8,"redAmount":30,"greenAmount":28}),
  ("Clumped Emulsion",{"grainType":2,"clumpAmt":85,"clumpScale":42,"redAmount":70,"blueAmount":85}),
  ("Fine Sand",{"grainType":3,"redAmount":55,"greenAmount":50,"blueAmount":60,"grainSoftness":15}),
  ("Vintage Print",{"fadeAmt":30,"dustAmt":35,"scratchAmt":30,"vignetteAmt":40,"saturation":-35,"redAmount":65}),
  ("Gaussian Noise",{"grainType":1,"redAmount":60,"greenAmount":60,"blueAmount":60,"monochromatic":True}),
  ("Halation Grain",{"halationAmt":55,"redAmount":55,"blueAmount":70,})],
 margin=96)

effect("film-process", "BCC Film Process", "BCC Film Style",
 "Full photochemical chain: exposure, dye crossover, print contrast, saturation, grain, halation, gate weave and vignette in one pass.",
 [F("exposure","Exposure (stops)",0.15,-3,3), F("contrast","Contrast (%)",22,-80,100),
  F("saturation","Saturation (%)",12,-100,150), F("temperature","Temperature (%)",8,-100,100),
  F("tint","Tint (%)",0,-100,100), F("shadowColorAmt","Shadow Color Amount (%)",18,0,100),
  C("shadowColor","Shadow Color","#1e3040"), F("highlightColorAmt","Highlight Color Amount (%)",14,0,100),
  C("highlightColor","Highlight Color","#ffe2b8"), F("crossover","Dye Crossover (%)",30,0,100),
  F("blackPoint","Black Point (%)",6,0,50), F("whitePoint","White Point (%)",97,50,100),
  F("shoulder","Shoulder (%)",42,0,100), F("toe","Toe (%)",34,0,100),
  F("fadeAmt","Fade Amount (%)",6,0,70), F("grainAmount","Grain Amount (%)",30,0,100),
  F("grainSize","Grain Size (px)",1.8,0.5,8), F("grainShadow","Grain in Shadows (%)",65,0,100),
  F("halationAmt","Halation Amount (%)",24,0,100), C("halationColor","Halation Color","#ff4218"),
  F("halationRadius","Halation Radius (px)",28,2,160), F("bloomAmt","Bloom Amount (%)",20,0,200),
  F("bloomRadius","Bloom Radius (px)",40,2,200), F("gateWeave","Gate Weave (px)",2.5,0,30),
  F("flickerAmt","Flicker Amount (%)",7,0,100), F("flickerSpeed","Flicker Speed (Hz)",10,1,30),
  F("vignetteAmt","Vignette Amount (%)",26,0,100), F("vignetteSize","Vignette Size (%)",75,10,150),
  F("detailAmt","Detail Amount (%)",18,0,100), F("softness","Softness (px)",3,0,30),
  E("stockLook","Stock Look",["Neutral","Warm Print","Cool Print","Faded","Punchy","Muted"],0),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100),
  F("skinProtect","Skin Protection (%)",30,0,100)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec2 weave = (fx_hash2(vec2(floor(t * 16.0), seed)) - 0.5) * gateWeave;
    vec4 src = cx_straight(uv + fx_uv(weave));
    vec3 col = src.rgb;
    if (softness > 0.5) col = mix(col, fx_straight(cx_blur(uv, softness)).rgb, 0.55);
    int stock = int(floor(stockLook + 0.5));
    float temp = temperature; float sat = saturation; float con = contrast; float fade = fadeAmt;
    if (stock == 1) { temp += 35.0; sat += 12.0; }
    else if (stock == 2) { temp -= 38.0; sat -= 8.0; }
    else if (stock == 3) { fade += 34.0; sat -= 38.0; con -= 18.0; }
    else if (stock == 4) { sat += 42.0; con += 24.0; }
    else if (stock == 5) { sat -= 42.0; con -= 8.0; }
    col *= pow(2.0, exposure);
    // Dye crossover: channels respond with different curves.
    float cross = crossover / 100.0;
    vec3 dye = vec3(pow(max(col.r, 0.0), 1.0 + cross * 0.16),
                    pow(max(col.g, 0.0), 1.0 - cross * 0.05),
                    pow(max(col.b, 0.0), 1.0 + cross * 0.24));
    col = mix(col, dye, 0.75);
    float bp = blackPoint / 100.0; float wp = max(whitePoint / 100.0, bp + 0.05);
    col = clamp((col - bp) / (wp - bp), 0.0, 2.5);
    float sh = shoulder / 100.0; float toeK = toe / 100.0;
    col = col / (col + mix(0.6, 0.26, sh)) * mix(1.5, 1.26, sh);
    col = mix(col, pow(max(col, vec3(0.0)), vec3(1.0 + toeK * 0.55)), toeK * (1.0 - smoothstep(0.0, 0.45, col)));
    col = (col - 0.18) * (1.0 + con / 100.0) + 0.18;
    col = cx_sat(max(col, vec3(0.0)), 1.0 + sat / 100.0);
    vec3 hsv = fx_rgb2hsv(max(src.rgb, vec3(0.0)));
    float skinW = smoothstep(0.12, 0.02, abs(hsv.x - 0.06)) * smoothstep(0.08, 0.3, hsv.y);
    col = mix(col, src.rgb * pow(2.0, exposure * 0.6), skinW * skinProtect / 100.0);
    col.r *= 1.0 + temp / 100.0 * 0.18; col.b *= 1.0 - temp / 100.0 * 0.18;
    col.g *= 1.0 - tint / 100.0 * 0.12;
    float luma = fx_luma(col);
    col = mix(col, shadowColor.rgb * (0.28 + luma), shadowColorAmt / 100.0 * (1.0 - smoothstep(0.02, 0.5, luma)));
    col = mix(col, highlightColor.rgb * max(luma, 0.4), highlightColorAmt / 100.0 * smoothstep(0.52, 1.0, luma));
    col = mix(col, col * (1.0 - fade / 180.0) + fade / 220.0, clamp(fade, 0.0, 100.0) / 100.0);
    if (detailAmt > 0.01) {
        vec3 blurC = fx_straight(cx_blur(uv, 14.0)).rgb;
        col += (col - blurC) * (detailAmt / 100.0) * 0.7;
    }
    if (bloomAmt > 0.01) {
        vec3 hi = fx_straight(cx_blur(uv, bloomRadius)).rgb;
        col += fx_bright(vec4(hi, 1.0), 0.5, 0.32).rgb * (bloomAmt / 100.0) * 0.75;
    }
    if (halationAmt > 0.01) {
        vec3 hi = fx_straight(cx_blur(uv, halationRadius)).rgb;
        float hiW = smoothstep(0.52, 1.0, fx_luma(hi)) * (1.0 - smoothstep(0.78, 1.0, fx_luma(src.rgb)) * 0.7);
        col += halationColor.rgb * hiW * (halationAmt / 100.0) * 0.6;
    }
    col *= 1.0 + (fx_noise(vec2(t * flickerSpeed, seed)) - 0.5) * (flickerAmt / 100.0) * 0.55;
    float g = cx_grain(uv, grainSize, floor(t * 24.0));
    col += g * (grainAmount / 100.0) * 0.19 * mix(1.0, 1.0 - luma, grainShadow / 100.0);
    vec2 vd = uv - 0.5; vd.x *= aurea.region.z / max(aurea.region.w, 1.0);
    col *= 1.0 - smoothstep(vignetteSize / 200.0, vignetteSize / 100.0, length(vd)) * (vignetteAmt / 100.0);
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, src.a, blendAmt / 100.0));
}""",
 [("Warm Print",{"stockLook":1,"exposure":0.25,"halationAmt":38,"grainAmount":38}),
  ("Cool Print",{"stockLook":2,"shadowColorAmt":32,"saturation":-5}),
  ("Faded Stock",{"stockLook":3,"fadeAmt":18,"grainAmount":48,"vignetteAmt":40}),
  ("Punchy Blockbuster",{"stockLook":4,"contrast":38,"saturation":30,"bloomAmt":38}),
  ("Muted Indie",{"stockLook":5,"contrast":8,"fadeAmt":16,"grainAmount":42}),
  ("Overexposed",{"exposure":1.1,"shoulder":70,"bloomAmt":55,"halationAmt":50}),
  ("Underexposed",{"exposure":-0.9,"toe":65,"blackPoint":14,"grainAmount":55,"grainShadow":90}),
  ("Teal Orange",{"shadowColor":"#0e3848","shadowColorAmt":45,"highlightColor":"#ffb060","highlightColorAmt":40,"saturation":22}),
  ("Bleached",{"saturation":-55,"contrast":42,"blackPoint":12,"crossover":55}),
  ("Soft Dream",{"softness":12,"bloomAmt":65,"bloomRadius":70,"detailAmt":4,"exposure":0.35}),
  ("Gritty 16mm",{"grainAmount":75,"grainSize":2.7,"gateWeave":7,"flickerAmt":26,"vignetteAmt":45}),
  ("Clean Film",{"grainAmount":14,"halationAmt":12,"contrast":14,"saturation":8,"detailAmt":30}),
  ("Cross Process",{"crossover":90,"temperature":-30,"shadowColorAmt":40,"highlightColorAmt":35,"saturation":35})],
 margin=256)

effect("fish-eye", "BCC Fisheye", "BCC Lens",
 "Fisheye lens distortion with field-of-view control, projection models, chromatic aberration, vignette and glass reflections.",
 [P("center","Center",[0.5,0.5]), F("fov","Field of View (deg)",150,40,220),
  F("amount","Amount (%)",72,-100,100), E("projection","Projection",["Equidistant","Equisolid","Stereographic","Orthographic","Rectilinear"],0),
  F("radius","Radius (%)",88,20,160), F("aspect","Aspect Ratio",1,0.4,2.5),
  A("rotation","Rotation (deg)",0), F("chromaAmt","Chromatic Aberration (px)",5,0,50),
  F("vignetteAmt","Vignette Amount (%)",38,0,100), F("vignetteSize","Vignette Size (%)",72,10,150),
  C("outsideColor","Outside Color","#000000"), F("outsideOpacity","Outside Opacity (%)",100,0,100),
  F("edgeSoftness","Edge Softness (%)",18,0,100), F("highlightAmt","Glass Highlight (%)",16,0,100),
  P("lightPos","Light Position",[0.32,0.26]), F("highlightSize","Highlight Size (%)",30,5,100),
  C("highlightColor","Highlight Color","#ffffff"), F("rimAmt","Rim Reflection (%)",12,0,100),
  F("barrelCorrect","Barrel Correction (%)",0,-100,100), F("zoom","Zoom (%)",100,30,300),
  F("centerShiftX","Center Shift X (px)",0,-400,400), F("centerShiftY","Center Shift Y (px)",0,-400,400),
  F("sharpenAmt","Sharpen Amount (%)",16,0,100), F("grainAmt","Grain Amount (%)",0,0,100),
  F("saturation","Saturation (%)",6,-100,100), F("contrast","Contrast (%)",8,-60,80),
  F("pulseAmt","Pulse Amount (%)",0,0,100), F("pulseSpeed","Pulse Speed (Hz)",1,0,6),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100),
  B("invert","Invert (Defish)",False), F("squeeze","Squeeze (%)",0,-80,80)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    float pulse = 1.0 + (pulseAmt / 100.0) * 0.18 * sin(t * pulseSpeed * 6.2831853);
    vec2 ctr = center + fx_uv(vec2(centerShiftX, centerShiftY));
    vec2 d = uv - ctr;
    d.x *= aurea.region.z / max(aurea.region.w, 1.0);
    d = fx_rot(d, -rotation);
    d.x /= max(aspect, 0.05);
    d.y *= 1.0 + squeeze / 100.0 * 0.5;
    float r = length(d) * 2.0 / max(radius / 100.0, 0.05) / max(zoom / 100.0, 0.05);
    float amt = amount / 100.0 * pulse * (invert > 0.5 ? -1.0 : 1.0);
    float halfFov = radians(clamp(fov, 20.0, 220.0)) * 0.5;
    int proj = int(floor(projection + 0.5));
    float theta = r * halfFov;
    float mapped;
    if (proj == 1) mapped = 2.0 * sin(theta * 0.5);
    else if (proj == 2) mapped = 2.0 * tan(theta * 0.5);
    else if (proj == 3) mapped = sin(theta);
    else if (proj == 4) mapped = tan(theta);
    else mapped = theta;
    float norm = proj == 1 ? 2.0 * sin(halfFov * 0.5) : (proj == 2 ? 2.0 * tan(halfFov * 0.5) : (proj == 3 ? sin(halfFov) : (proj == 4 ? tan(halfFov) : halfFov)));
    float srcR = mix(r, mapped / max(norm, 0.05), clamp(abs(amt), 0.0, 1.0) * sign(amt == 0.0 ? 1.0 : amt));
    if (amt < 0.0) srcR = mix(r, r * r * 1.25, clamp(-amt, 0.0, 1.0));
    srcR *= 1.0 + (barrelCorrect / 100.0) * (r * r - 0.4) * 0.35;
    vec2 dir = r > 0.0001 ? d / length(d) : vec2(0.0);
    vec2 sd = dir * srcR * (radius / 100.0) * (zoom / 100.0) * 0.5;
    sd.x *= max(aspect, 0.05);
    sd.y /= 1.0 + squeeze / 100.0 * 0.5;
    sd = fx_rot(sd, rotation);
    sd.x /= aurea.region.z / max(aurea.region.w, 1.0);
    vec2 suv = ctr + sd;
    vec4 col = cx_straight(suv);
    if (chromaAmt > 0.01) {
        vec2 coff = fx_uv(dir * chromaAmt * r);
        col.r = cx_straight(suv + coff).r;
        col.b = cx_straight(suv - coff).b;
    }
    if (sharpenAmt > 0.01) {
        vec3 blurC = fx_straight(cx_blur(suv, 2.5)).rgb;
        col.rgb += (col.rgb - blurC) * (sharpenAmt / 100.0);
    }
    col.rgb = cx_sat(col.rgb, 1.0 + saturation / 100.0);
    col.rgb = (col.rgb - 0.18) * (1.0 + contrast / 100.0) + 0.18;
    float disc = smoothstep(1.0, 1.0 - edgeSoftness / 100.0 * 0.22, r);
    float spec = pow(max(1.0 - length((uv - lightPos) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0)) * mix(3.2, 1.1, highlightSize / 100.0), 0.0), 2.4);
    col.rgb += highlightColor.rgb * spec * (highlightAmt / 100.0) * disc;
    float rim = smoothstep(0.78, 0.99, r) * disc;
    col.rgb += vec3(0.65, 0.78, 1.0) * rim * (rimAmt / 100.0) * 0.7;
    col.rgb *= 1.0 - smoothstep(vignetteSize / 130.0, vignetteSize / 65.0, r) * (vignetteAmt / 100.0);
    col.rgb += cx_grain(uv, 1.6, floor(t * 24.0)) * (grainAmt / 100.0) * 0.16;
    col.rgb = mix(outsideColor.rgb, col.rgb, disc);
    float alpha = mix(outsideOpacity / 100.0, col.a, disc);
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col.rgb, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, alpha, blendAmt / 100.0));
}""",
 [("Skate Video",{"fov":185,"amount":92,"radius":96,"chromaAmt":9,"vignetteAmt":52}),
  ("Subtle Barrel",{"fov":95,"amount":38,"vignetteAmt":18,"highlightAmt":6}),
  ("Peephole",{"fov":205,"amount":100,"radius":72,"outsideColor":"#050505","highlightAmt":30}),
  ("Defish Correct",{"invert":True,"amount":62,"fov":130,"barrelCorrect":35}),
  ("Stereographic",{"projection":2,"fov":170,"amount":88,"radius":92}),
  ("Orthographic Ball",{"projection":3,"fov":180,"amount":95,"highlightAmt":42,"rimAmt":35}),
  ("Rectilinear Wide",{"projection":4,"fov":120,"amount":70,"zoom":82}),
  ("Oval Anamorphic",{"aspect":1.7,"fov":160,"amount":85,"squeeze":30}),
  ("Glass Dome",{"highlightAmt":60,"highlightSize":24,"rimAmt":50,"amount":78}),
  ("Pulsing Lens",{"pulseAmt":75,"pulseSpeed":1.7,"amount":85,"fov":175}),
  ("Chroma Edge",{"chromaAmt":26,"amount":90,"fov":180,"sharpenAmt":30}),
  ("No Vignette",{"vignetteAmt":0,"amount":80,"radius":110,"edgeSoftness":45}),
  ("Extreme 220",{"fov":220,"amount":100,"radius":100,"chromaAmt":14,"grainAmt":25})],
 margin=256)

effect("flash", "BCC Flash", "BCC Transitions",
 "Camera-flash transition: a hot white peak with radial glow, chromatic split and afterimage decay crosses into the reveal layer.",
 [F("percentDone","Percent Done (%)",50,0,100), L("revealLayer","Layer to Reveal"),
  C("flashColor","Flash Color","#ffffff"), F("flashIntensity","Flash Intensity (%)",130,0,400),
  P("flashCenter","Flash Center",[0.5,0.42]), F("flashRadius","Flash Radius (%)",85,10,220),
  F("falloff","Falloff (%)",55,0,100), F("peakWidth","Peak Width (%)",30,4,90),
  F("afterimageAmt","Afterimage Amount (%)",28,0,100), F("afterimageDecay","Afterimage Decay (%)",60,0,100),
  F("chromaAmt","Chromatic Split (px)",8,0,60), F("zoomAmt","Zoom Amount (%)",7,0,50),
  F("blurAmt","Blur at Peak (px)",18,0,140), F("saturationPeak","Saturation Peak (%)",-35,-100,100),
  F("contrastPeak","Contrast Peak (%)",18,-80,120), F("glowAmt","Glow Amount (%)",45,0,220),
  F("glowRadius","Glow Radius (px)",55,2,240), F("streakAmt","Streak Amount (%)",18,0,100),
  A("streakAngle","Streak Angle (deg)",90), F("doubleFlash","Double Flash (%)",0,0,100),
  F("flickerAmt","Flicker Amount (%)",12,0,100), F("vignettePeak","Vignette at Peak (%)",12,0,100),
  F("grainAmt","Grain Amount (%)",8,0,100), B("animateAuto","Auto Animate (clip length)",False),
  F("autoDuration","Auto Duration (s)",1.4,0.2,10), E("easing","Easing",["Linear","Smooth","Ease In","Ease Out"],1),
  F("midpoint","Midpoint (%)",50,10,90), E("blendMode","Blend Mode",BLEND,0),
  F("blendAmt","Blend Amount (%)",100,0,100), B("reverse","Reverse Direction",False),
  F("temperaturePeak","Temperature Peak (%)",10,-100,100), F("holdPeak","Hold Peak (%)",0,0,60)],
 r"""
vec4 cx_reveal(vec2 uv) {
    if (revealLayer_connected) return fx_straight(textureLod(revealLayer, cx_edge_uv(uv), 0.0));
    vec4 s = cx_straight(uv);
    return vec4(cx_sat(s.rgb, 1.25) * vec3(1.04, 1.0, 0.94), s.a);
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    float p = percentDone / 100.0;
    if (animateAuto > 0.5) p = clamp(aurea.time.x / max(autoDuration, 0.05), 0.0, 1.0);
    if (reverse > 0.5) p = 1.0 - p;
    int ez = int(floor(easing + 0.5));
    if (ez == 1) p = p * p * (3.0 - 2.0 * p);
    else if (ez == 2) p = p * p;
    else if (ez == 3) p = 1.0 - (1.0 - p) * (1.0 - p);
    float mid = midpoint / 100.0;
    float width = max(peakWidth / 100.0, 0.03);
    float bell = exp(-pow((p - mid) / width, 2.0));
    if (doubleFlash > 0.01) {
        float bell2 = exp(-pow((p - mid - 0.17) / (width * 0.55), 2.0));
        bell = max(bell, bell2 * (doubleFlash / 100.0));
    }
    bell = max(bell, smoothstep(mid - holdPeak / 200.0, mid, p) * (1.0 - smoothstep(mid, mid + holdPeak / 200.0, p)) * step(0.01, holdPeak));
    float flick = 1.0 + (fx_noise(vec2(t * 26.0, seed)) - 0.5) * (flickerAmt / 100.0) * bell;
    float zoom = 1.0 + (zoomAmt / 100.0) * bell;
    vec2 zuv = flashCenter + (uv - flashCenter) / zoom;
    vec4 src = blurAmt * bell > 0.5 ? fx_straight(cx_blur(zuv, blurAmt * bell)) : cx_straight(zuv);
    vec4 rev = blurAmt * bell > 0.5 ? cx_reveal(zuv) : cx_reveal(zuv);
    float mixT = smoothstep(mid - 0.16, mid + 0.16, p);
    vec3 col = mix(src.rgb, rev.rgb, mixT);
    float alpha = mix(src.a, rev.a, mixT);
    // Afterimage: inverted ghost of source decaying after peak.
    float after = smoothstep(mid, mid + 0.42, p) * (1.0 - smoothstep(mid + 0.42, 1.0, p));
    after *= afterimageDecay / 100.0;
    col = mix(col, vec3(1.0) - src.rgb * 0.85, after * (afterimageAmt / 100.0) * 0.55);
    col = cx_sat(col, 1.0 + (saturationPeak / 100.0) * bell);
    col = (col - 0.18) * (1.0 + (contrastPeak / 100.0) * bell) + 0.18;
    vec2 d = uv - flashCenter; d.x *= aurea.region.z / max(aurea.region.w, 1.0);
    float radial = pow(clamp(1.0 - length(d) / max(flashRadius / 100.0, 0.05), 0.0, 1.0), mix(0.7, 2.6, falloff / 100.0));
    float flash = bell * flick * (flashIntensity / 100.0);
    col += flashColor.rgb * radial * flash;
    col += flashColor.rgb * bell * flash * 0.32;
    if (glowAmt > 0.01) {
        vec3 hi = fx_straight(cx_blur(uv, glowRadius)).rgb;
        col += fx_bright(vec4(hi, 1.0), 0.45, 0.35).rgb * flashColor.rgb * (glowAmt / 100.0) * bell;
    }
    if (streakAmt > 0.01) {
        vec2 dir = fx_dir(streakAngle);
        float along = abs(dot(d, vec2(-dir.y, dir.x)));
        float streak = exp(-along * 26.0) * exp(-length(d) * 1.7);
        col += flashColor.rgb * streak * (streakAmt / 100.0) * bell * 1.4;
    }
    if (chromaAmt > 0.01 && bell > 0.01) {
        vec2 coff = fx_uv(normalize(d + vec2(0.0001)) * chromaAmt * bell);
        col.r = mix(col.r, cx_straight(uv + coff).r + radial * flash * 0.5, 0.65);
        col.b = mix(col.b, cx_straight(uv - coff).b + radial * flash * 0.5, 0.65);
    }
    col.r *= 1.0 + temperaturePeak / 100.0 * bell * 0.2;
    col.b *= 1.0 - temperaturePeak / 100.0 * bell * 0.2;
    vec2 vd = uv - 0.5;
    col *= 1.0 - smoothstep(0.3, 0.9, length(vd)) * (vignettePeak / 100.0) * bell;
    col += cx_grain(uv, 1.5, floor(t * 24.0)) * (grainAmt / 100.0) * 0.18 * (0.3 + bell);
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, alpha, blendAmt / 100.0));
}""",
 [("Paparazzi",{"percentDone":50,"flashIntensity":190,"doubleFlash":65,"streakAmt":35}),
  ("Soft Flash",{"percentDone":50,"flashIntensity":75,"peakWidth":55,"blurAmt":30,"glowAmt":65}),
  ("Hard Pop",{"percentDone":50,"flashIntensity":260,"peakWidth":14,"chromaAmt":16}),
  ("Warm Flash",{"percentDone":50,"flashColor":"#ffd9a8","temperaturePeak":55,"flashIntensity":150}),
  ("Blue Strobe",{"percentDone":50,"flashColor":"#a8d8ff","temperaturePeak":-45,"doubleFlash":80,"flickerAmt":40}),
  ("Afterimage Burn",{"percentDone":62,"afterimageAmt":85,"afterimageDecay":90,"flashIntensity":110}),
  ("Off Center Flash",{"percentDone":50,"flashCenter":[0.72,0.3],"flashRadius":62,"streakAmt":45}),
  ("Full Frame White",{"percentDone":50,"flashRadius":210,"flashIntensity":230,"falloff":18}),
  ("Subtle Cut",{"percentDone":50,"flashIntensity":45,"peakWidth":40,"blurAmt":8,"glowAmt":15}),
  ("Auto Strobe",{"animateAuto":True,"autoDuration":1.0,"percentDone":50,"doubleFlash":70}),
  ("Held Peak",{"percentDone":50,"holdPeak":45,"flashIntensity":170}),
  ("Desat Blast",{"percentDone":50,"saturationPeak":-95,"contrastPeak":55,"flashIntensity":180}),
  ("Zoom Flash",{"percentDone":50,"zoomAmt":32,"blurAmt":42,"chromaAmt":20,"flashIntensity":160})],
 margin=256)

effect("gaussian-blur", "BCC Gaussian Blur", "BCC Blur & Sharpen",
 "True separable Gaussian blur with horizontal/vertical amounts, per-channel control, gamma-correct averaging and highlight bloom.",
 [F("blurAmount","Blur Amount (px)",26,0,300), F("horizontalAmount","Horizontal Amount (%)",100,0,250),
  F("verticalAmount","Vertical Amount (%)",100,0,250), A("blurAngle","Blur Angle (deg)",0),
  F("redAmount","Red Amount (%)",100,0,200), F("greenAmount","Green Amount (%)",100,0,200),
  F("blueAmount","Blue Amount (%)",100,0,200), F("alphaAmount","Alpha Amount (%)",100,0,200),
  F("gammaCorrect","Gamma Correction",1.8,0.4,3), F("highlightBoost","Highlight Boost (%)",14,0,200),
  F("highlightThresh","Highlight Threshold (%)",62,0,100), F("bloomAmt","Bloom Amount (%)",10,0,200),
  F("bloomRadius","Bloom Radius (px)",42,2,220), C("bloomColor","Bloom Color","#ffffff"),
  P("center","Center",[0.5,0.5]), F("centerProtect","Center Protection (%)",0,0,100),
  F("protectRadius","Protection Radius (%)",36,5,100), F("protectFeather","Protection Feather (%)",45,0,100),
  F("edgeProtect","Edge Protection (%)",0,0,100), F("saturation","Saturation (%)",0,-100,100),
  F("brightness","Brightness (%)",0,-60,80), F("contrast","Contrast (%)",0,-60,80),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100),
  F("sharpenAfter","Sharpen After (%)",0,0,100), F("noiseAmt","Noise Amount (%)",0,0,100),
  F("lengthAnim","Amount Animation (%)",0,0,100), B("repeatEdge","Repeat Edge Pixels",True),
  F("falloff","Falloff (%)",55,0,100), F("detailKeep","Detail Keep (%)",12,0,100),
  F("vignetteBlur","Vignette Blur Boost (%)",0,0,200), F("chromaShift","Chromatic Shift (px)",0,0,40)],
 "",
 [("Soft Focus",{"blurAmount":16,"highlightBoost":35,"bloomAmt":30,"detailKeep":30}),
  ("Heavy Blur",{"blurAmount":85,"highlightBoost":20}),
  ("Horizontal Only",{"blurAmount":70,"verticalAmount":0,"horizontalAmount":160}),
  ("Vertical Only",{"blurAmount":70,"horizontalAmount":0,"verticalAmount":160}),
  ("Diagonal Blur",{"blurAmount":75,"blurAngle":45}),
  ("Center Sharp",{"blurAmount":65,"centerProtect":92,"protectRadius":38}),
  ("Edge Blur Vignette",{"blurAmount":30,"vignetteBlur":160,"centerProtect":55}),
  ("Dream Bloom",{"blurAmount":34,"bloomAmt":85,"bloomRadius":80,"highlightBoost":65,"brightness":8}),
  ("RGB Channel Blur",{"blurAmount":60,"redAmount":170,"greenAmount":100,"blueAmount":45,"chromaShift":10}),
  ("Subtle Polish",{"blurAmount":7,"detailKeep":55,"highlightBoost":10}),
  ("Animated Pulse",{"blurAmount":55,"lengthAnim":85}),
  ("Noisy Soft",{"blurAmount":42,"noiseAmt":42,"saturation":-20}),
  ("Extreme Melt",{"blurAmount":190,"highlightBoost":45,"bloomAmt":55})],
 margin=320,
 passes=[{"shader": "pass1.frag", "target": "fxa"}, {"shader": "pass2.frag", "inputs": {"fxa": "fxa"}}],
 extra={
 "pass1.frag": r"""
vec4 cx_sep(vec2 uv, vec2 dir, float sigma, sampler2D tex, bool useTex) {
    if (sigma < 0.4) return useTex ? textureLod(tex, uv, 0.0) : cx_src(uv);
    int taps = cx_taps();
    vec4 sum = vec4(0.0); float wsum = 0.0;
    vec3 chanAmt = vec3(redAmount, greenAmount, blueAmount) / 100.0;
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float s = float(i) / float(max(taps - 1, 1)) * 2.0 - 1.0;
        float w = exp(-s * s * mix(1.4, 4.6, falloff / 100.0));
        vec3 rgb;
        rgb.r = (useTex ? fx_straight(textureLod(tex, uv + fx_uv(dir * s * sigma * chanAmt.r), 0.0)) : cx_straight(uv + fx_uv(dir * s * sigma * chanAmt.r))).r;
        rgb.g = (useTex ? fx_straight(textureLod(tex, uv + fx_uv(dir * s * sigma * chanAmt.g), 0.0)) : cx_straight(uv + fx_uv(dir * s * sigma * chanAmt.g))).g;
        rgb.b = (useTex ? fx_straight(textureLod(tex, uv + fx_uv(dir * s * sigma * chanAmt.b), 0.0)) : cx_straight(uv + fx_uv(dir * s * sigma * chanAmt.b))).b;
        float a = (useTex ? fx_straight(textureLod(tex, uv + fx_uv(dir * s * sigma * (alphaAmount / 100.0)), 0.0)) : cx_straight(uv + fx_uv(dir * s * sigma * (alphaAmount / 100.0)))).a;
        vec3 lin = pow(max(rgb, vec3(0.0)), vec3(gammaCorrect)) * (repeatEdge > 0.5 ? 1.0 : a);
        sum += vec4(lin, a) * w; wsum += w;
    }
    vec4 col = sum / max(wsum, 1e-5);
    col.rgb = pow(max(col.rgb, vec3(0.0)), vec3(1.0 / max(gammaCorrect, 0.1)));
    return fx_out(vec4(col.rgb, clamp(col.a, 0.0, 1.0)));
}
float cx_sigma(vec2 uv) {
    float t = cx_time();
    float amt = blurAmount * (1.0 + (lengthAnim / 100.0) * 0.55 * sin(t * 2.0));
    vec2 d = uv - center;
    amt *= 1.0 + (vignetteBlur / 100.0) * smoothstep(0.12, 0.62, length(d));
    return amt;
}
vec4 aurea_main(vec2 uv) {
    vec2 dir = fx_rot(vec2(1.0, 0.0), blurAngle);
    return cx_sep(uv, dir, cx_sigma(uv) * horizontalAmount / 100.0, aurea_source, false);
}
""",
 "pass2.frag": r"""
vec4 cx_sep2(vec2 uv, vec2 dir, float sigma) {
    if (sigma < 0.4) return fx_straight(textureLod(fxa, uv, 0.0));
    int taps = cx_taps();
    vec4 sum = vec4(0.0); float wsum = 0.0;
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float s = float(i) / float(max(taps - 1, 1)) * 2.0 - 1.0;
        float w = exp(-s * s * mix(1.4, 4.6, falloff / 100.0));
        vec4 smp = fx_straight(textureLod(fxa, uv + fx_uv(dir * s * sigma), 0.0));
        vec3 lin = pow(max(smp.rgb, vec3(0.0)), vec3(gammaCorrect));
        sum += vec4(lin, smp.a) * w; wsum += w;
    }
    vec4 col = sum / max(wsum, 1e-5);
    col.rgb = pow(max(col.rgb, vec3(0.0)), vec3(1.0 / max(gammaCorrect, 0.1)));
    return vec4(col.rgb, clamp(col.a, 0.0, 1.0));
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    float amt = blurAmount * (1.0 + (lengthAnim / 100.0) * 0.55 * sin(t * 2.0));
    vec2 d = uv - center;
    amt *= 1.0 + (vignetteBlur / 100.0) * smoothstep(0.12, 0.62, length(d));
    vec2 dir = fx_rot(vec2(0.0, 1.0), blurAngle);
    vec4 col = cx_sep2(uv, dir, amt * verticalAmount / 100.0);
    vec4 orig = cx_straight(uv);
    col.rgb = mix(col.rgb, orig.rgb, detailKeep / 100.0 * 0.5);
    if (chromaShift > 0.01) {
        vec2 coff = fx_uv(vec2(chromaShift, 0.0));
        col.r = mix(col.r, cx_straight(uv + coff).r, 0.55);
        col.b = mix(col.b, cx_straight(uv - coff).b, 0.55);
    }
    vec3 hi = fx_bright(vec4(col.rgb, 1.0), highlightThresh / 100.0, 0.3).rgb;
    col.rgb += hi * (highlightBoost / 100.0) * 0.7;
    if (bloomAmt > 0.01) {
        vec3 bh = fx_straight(cx_blur(uv, bloomRadius)).rgb;
        col.rgb += fx_bright(vec4(bh, 1.0), highlightThresh / 100.0, 0.35).rgb * bloomColor.rgb * (bloomAmt / 100.0);
    }
    col.rgb = cx_sat(col.rgb, 1.0 + saturation / 100.0);
    col.rgb = (col.rgb - 0.18) * (1.0 + contrast / 100.0) + 0.18 + brightness / 100.0 * 0.2;
    col.rgb += cx_grain(uv, 1.5, floor(t * 24.0)) * (noiseAmt / 100.0) * 0.15;
    if (sharpenAfter > 0.01) {
        vec3 blurC = fx_straight(cx_blur(uv, 2.5)).rgb;
        col.rgb += (col.rgb - blurC) * (sharpenAfter / 100.0);
    }
    float protect = 0.0;
    if (centerProtect > 0.01) {
        float dist = length(d * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0));
        protect = smoothstep(protectRadius / 100.0, protectRadius / 100.0 * (1.0 - protectFeather / 130.0), dist) * centerProtect / 100.0;
    }
    if (edgeProtect > 0.01) protect = max(protect, clamp(cx_edge(uv, 2.0) * 2.4, 0.0, 1.0) * edgeProtect / 100.0);
    col.rgb = mix(col.rgb, orig.rgb, protect);
    col.a = mix(col.a, orig.a, protect);
    vec3 blended = fx_blend(orig.rgb, max(col.rgb, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, col.a, blendAmt / 100.0));
}
vec4 aurea_main(vec2 uv) { return cx_finish(uv, cx_core(uv)); }
"""})

STAR_HELPER = r"""
vec3 cx_star_axis(vec2 uv, vec2 dir, float len, float thresh, float soft, float taper) {
    int taps = cx_taps(); vec3 sum = vec3(0.0); float wsum = 0.0;
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float s = float(i) / float(max(taps - 1, 1)) * 2.0 - 1.0;
        vec3 smp = fx_straight(cx_blur(uv + fx_uv(dir * s * len), 3.0)).rgb;
        float w = exp(-abs(s) * mix(1.2, 4.2, taper));
        sum += fx_bright(vec4(smp, 1.0), thresh, soft).rgb * w; wsum += w;
    }
    return sum / max(wsum, 1e-5);
}
"""

effect("glare", "BCC Glare", "BCC Lights",
 "Sharp star glare generated from bright areas: thresholded luminance spawns tapered rays with ring, colour variance and scale variance.",
 [F("threshold","Glare Threshold (%)",34,0,100), F("brightness","Glare Brightness (%)",85,0,300),
  F("scale","Glare Scale (x)",1.15,0.1,4), F("scaleAspect","Glare Scale Aspect (%)",0,-100,100),
  A("angle","Glare Angle (deg)",0), C("rayColor","Glare Ray Color","#cfe4ff"),
  E("rayShape","Glare Ray Shape",["Taper","Straight"],0), F("rayWidth","Glare Ray Width (px)",150,10,600),
  F("rayHeight","Glare Ray Height (px)",150,10,600), I("rayCount","Glare Ray Counts",4,2,12),
  F("scaleVariance","Glare Ray Scale Variance (%)",28,0,100), F("colorVariance","Glare Ray Color Variance (%)",22,0,100),
  B("ringOn","Glare Ring On",True), F("ringScale","Glare Ring Scale (x)",1.1,0.1,4),
  F("ringSaturation","Glare Ring Saturation (%)",45,0,150), F("ringIntensity","Glare Ring Intensity (%)",42,0,200),
  F("preserveAlpha","Glare Preserve Alpha (%)",55,0,100), F("sourceOpacity","Source Opacity (%)",100,0,100),
  F("glowAmt","Core Glow Amount (%)",35,0,200), F("glowRadius","Core Glow Radius (px)",34,2,200),
  F("twinkleAmt","Twinkle Amount (%)",18,0,100), F("twinkleSpeed","Twinkle Speed (Hz)",2.4,0,12),
  F("rotationSpeed","Rotation Speed (deg/s)",0,-90,90), E("blendMode","Blend Mode",BLEND,1),
  F("blendAmt","Blend Amount (%)",100,0,100), B("glareOnly","Glare Only View",False),
  F("saturation","Saturation (%)",8,-100,100), F("warmth","Warmth (%)",0,-100,100),
  F("chromaAmt","Chromatic Rays (px)",3,0,40), F("detailKeep","Detail Keep (%)",55,0,100),
  F("diffusion","Diffusion (%)",6,0,100), F("highlightBoost","Highlight Boost (%)",22,0,200)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    vec3 base = src.rgb;
    if (diffusion > 0.01) base = mix(base, fx_straight(cx_blur(uv, 7.0)).rgb, diffusion / 100.0 * 0.6);
    base = mix(base, src.rgb, detailKeep / 100.0 * 0.4);
    float thresh = threshold / 100.0;
    float taper = rayShape < 0.5 ? 0.72 : 0.22;
    float twinkle = 1.0 + (twinkleAmt / 100.0) * 0.45 * sin(t * twinkleSpeed * 6.2831853 + fx_hash(floor(fx_px(uv) / 90.0)) * 6.28);
    vec3 glare = vec3(0.0);
    int rays = int(floor(rayCount + 0.5));
    for (int i = 0; i < 12; ++i) {
        if (i >= rays) break;
        float fi = float(i);
        float var = 1.0 + (fx_hash(vec2(fi * 3.7, seed)) - 0.5) * (scaleVariance / 100.0) * 1.4;
        float a = angle + radians(rotationSpeed) * t + fi * 3.14159265 / float(max(rays, 1));
        vec2 dir = fx_dir(a);
        float len = (abs(dir.x) * rayWidth + abs(dir.y) * rayHeight) * scale * var;
        len *= 1.0 + (scaleAspect / 100.0) * dir.x * 0.6;
        vec3 axis = cx_star_axis(uv, dir, len, thresh, 0.28, taper);
        vec3 tint = mix(rayColor.rgb, fx_hsv2rgb(vec3(fract(0.58 + fi * 0.13 + seed * 0.01), 0.55, 1.0)), colorVariance / 100.0);
        glare += axis * tint;
    }
    glare /= float(max(rays, 1)) * 0.62;
    if (chromaAmt > 0.01) {
        vec2 coff = fx_uv(vec2(chromaAmt, 0.0));
        glare.r += cx_star_axis(uv + coff, fx_dir(angle), rayWidth * scale, thresh, 0.3, taper).r * 0.4;
        glare.b += cx_star_axis(uv - coff, fx_dir(angle), rayWidth * scale, thresh, 0.3, taper).b * 0.4;
    }
    vec3 core = cx_glow_pyramid(uv, thresh, 0.32, glowRadius * 0.4, glowRadius, glowRadius * 2.1, vec3(0.6, 0.85, 0.5));
    glare += core * rayColor.rgb * (glowAmt / 100.0);
    if (ringOn > 0.5) {
        float ringR = 46.0 * ringScale * scale;
        int taps = 24; vec3 ringSum = vec3(0.0);
        for (int i = 0; i < 24; ++i) {
            float a = float(i) / 24.0 * 6.2831853;
            vec3 smp = fx_straight(cx_blur(uv + fx_uv(vec2(cos(a), sin(a)) * ringR), 5.0)).rgb;
            ringSum += fx_bright(vec4(smp, 1.0), thresh, 0.3).rgb;
        }
        vec3 ring = ringSum / float(taps);
        ring = cx_sat(ring * rayColor.rgb * 1.8, 1.0 + ringSaturation / 100.0);
        glare += ring * (ringIntensity / 100.0) * 0.55;
    }
    glare *= (brightness / 100.0) * twinkle;
    vec3 col = fx_blend(base * (sourceOpacity / 100.0), clamp(base + glare, 0.0, 3.5), blendMode);
    col = mix(base, col, blendAmt / 100.0);
    col += fx_bright(vec4(src.rgb, 1.0), thresh, 0.3).rgb * (highlightBoost / 100.0) * 0.5;
    col = cx_sat(col, 1.0 + saturation / 100.0);
    col.r *= 1.0 + warmth / 100.0 * 0.15; col.b *= 1.0 - warmth / 100.0 * 0.15;
    float alpha = max(src.a, clamp(fx_luma(glare) * 1.5, 0.0, 1.0) * (preserveAlpha / 100.0));
    if (glareOnly > 0.5) { col = glare; alpha = clamp(fx_luma(glare) * 1.6, 0.0, 1.0); }
    return vec4(max(col, vec3(0.0)), alpha);
}""",
 [("Classic 4-Point",{"rayCount":4,"brightness":105,"threshold":30,"ringIntensity":55}),
  ("6-Point Star",{"rayCount":6,"rayWidth":190,"rayHeight":190,"brightness":95}),
  ("Anamorphic Glare",{"rayCount":2,"scaleAspect":85,"rayWidth":340,"rayHeight":60,"rayColor":"#7ab8ff"}),
  ("Warm Sun Glare",{"rayColor":"#ffd9a0","warmth":45,"brightness":125,"threshold":26,"ringSaturation":70}),
  ("Rainbow Rays",{"colorVariance":90,"rayCount":8,"brightness":110,"chromaAmt":12}),
  ("Twinkling",{"twinkleAmt":85,"twinkleSpeed":4.5,"rayCount":6,"brightness":115}),
  ("Rotating Star",{"rotationSpeed":24,"rayCount":5,"brightness":100}),
  ("Subtle Sparkle",{"brightness":42,"threshold":58,"rayWidth":90,"rayHeight":90,"glowAmt":18}),
  ("Huge Flare Star",{"scale":2.2,"rayWidth":260,"rayHeight":260,"brightness":150,"threshold":22}),
  ("Straight Rays",{"rayShape":1,"rayCount":4,"brightness":95,"ringOn":False}),
  ("Ring Halo",{"ringScale":2.3,"ringIntensity":110,"brightness":70,"glowAmt":55}),
  ("Glare Only",{"glareOnly":True,"brightness":140,"rayCount":6}),
  ("Cold Diamond",{"rayColor":"#bfe8ff","colorVariance":35,"chromaAmt":16,"brightness":120,"threshold":28})],
 margin=512, extra=STAR_HELPER + GLOW_HELPER)

effect("glint", "BCC Glint", "BCC Lights",
 "Sparkle glints on highlights: many small star bursts with density, size variance, colour variance and twinkle animation.",
 [F("threshold","Glint Threshold (%)",48,0,100), F("brightness","Glint Brightness (%)",95,0,300),
  F("density","Glint Density (%)",55,0,100), F("size","Glint Size (px)",64,8,320),
  F("sizeVariance","Size Variance (%)",45,0,100), I("rayCount","Ray Count",4,2,10),
  A("angle","Glint Angle (deg)",18), C("glintColor","Glint Color","#fff3d8"),
  F("colorVariance","Color Variance (%)",30,0,100), F("twinkleAmt","Twinkle Amount (%)",55,0,100),
  F("twinkleSpeed","Twinkle Speed (Hz)",3.2,0,14), F("coreAmt","Core Amount (%)",45,0,200),
  F("coreRadius","Core Radius (px)",16,2,120), F("ringAmt","Ring Amount (%)",16,0,100),
  F("ringScale","Ring Scale (x)",1.0,0.2,3.5), F("sourceOpacity","Source Opacity (%)",100,0,100),
  E("blendMode","Blend Mode",BLEND,1), F("blendAmt","Blend Amount (%)",100,0,100),
  B("glintOnly","Glint Only View",False), F("saturation","Saturation (%)",10,-100,100),
  F("warmth","Warmth (%)",12,-100,100), F("chromaAmt","Chromatic Glints (px)",2,0,36),
  F("rotationSpeed","Rotation Speed (deg/s)",4,-60,60), F("scaleAspect","Scale Aspect (%)",0,-100,100),
  E("rayShape","Ray Shape",["Taper","Straight","Diamond"],0), F("highlightBoost","Highlight Boost (%)",18,0,200),
  F("detailKeep","Detail Keep (%)",55,0,100), F("diffusion","Diffusion (%)",5,0,100),
  F("preserveAlpha","Preserve Alpha (%)",50,0,100), F("falloff","Ray Falloff (%)",62,0,100),
  F("seedDensity","Seed Density Offset",5,0,99), F("glowAmt","Ambient Glow (%)",18,0,200)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    vec3 base = src.rgb;
    if (diffusion > 0.01) base = mix(base, fx_straight(cx_blur(uv, 6.0)).rgb, diffusion / 100.0 * 0.55);
    base = mix(base, src.rgb, detailKeep / 100.0 * 0.4);
    float thresh = threshold / 100.0;
    float taper = rayShape < 0.5 ? 0.78 : (rayShape < 1.5 ? 0.25 : 0.55);
    // Density gate: cell hash decides where glints may appear.
    vec2 cell = floor(fx_px(uv) / 46.0);
    float gate = smoothstep(1.0 - density / 100.0, 1.0 - density / 100.0 + 0.35,
                             fx_hash(cell + vec2(seed + seedDensity, seedDensity * 2.0)));
    float twinkle = 1.0 + (twinkleAmt / 100.0) * 0.65 * sin(t * twinkleSpeed * 6.2831853 + fx_hash(cell + seed) * 6.2831853);
    vec3 glint = vec3(0.0);
    int rays = int(floor(rayCount + 0.5));
    for (int i = 0; i < 10; ++i) {
        if (i >= rays) break;
        float fi = float(i);
        float var = 1.0 + (fx_hash(vec2(fi * 4.3, seed + seedDensity)) - 0.5) * (sizeVariance / 100.0) * 1.5;
        float a = angle + radians(rotationSpeed) * t + fi * 3.14159265 / float(max(rays, 1));
        vec2 dir = fx_dir(a);
        float len = size * var * (1.0 + (scaleAspect / 100.0) * dir.x * 0.55);
        vec3 axis = cx_star_axis(uv, dir, len, thresh, 0.24, taper * (0.5 + falloff / 100.0));
        vec3 tint = mix(glintColor.rgb, fx_hsv2rgb(vec3(fract(0.11 + fi * 0.16 + seed * 0.01), 0.5, 1.0)), colorVariance / 100.0);
        glint += axis * tint;
    }
    glint /= float(max(rays, 1)) * 0.58;
    glint *= mix(0.35, 1.0, gate) * twinkle;
    vec3 core = cx_glow_pyramid(uv, thresh, 0.3, coreRadius * 0.4, coreRadius, coreRadius * 2.2, vec3(0.65, 0.85, 0.45));
    glint += core * glintColor.rgb * (coreAmt / 100.0);
    glint += core * (glowAmt / 100.0) * 0.55;
    if (ringAmt > 0.01) {
        float ringR = 30.0 * ringScale;
        vec3 ringSum = vec3(0.0);
        for (int i = 0; i < 20; ++i) {
            float a = float(i) / 20.0 * 6.2831853;
            ringSum += fx_bright(vec4(fx_straight(cx_blur(uv + fx_uv(vec2(cos(a), sin(a)) * ringR), 4.0)).rgb, 1.0), thresh, 0.3).rgb;
        }
        glint += (ringSum / 20.0) * glintColor.rgb * (ringAmt / 100.0) * 0.8;
    }
    if (chromaAmt > 0.01) {
        vec2 coff = fx_uv(vec2(chromaAmt, 0.0));
        glint.r += cx_star_axis(uv + coff, fx_dir(angle), size, thresh, 0.26, taper).r * 0.35;
        glint.b += cx_star_axis(uv - coff, fx_dir(angle), size, thresh, 0.26, taper).b * 0.35;
    }
    glint *= brightness / 100.0;
    vec3 col = fx_blend(base * (sourceOpacity / 100.0), clamp(base + glint, 0.0, 3.5), blendMode);
    col = mix(base, col, blendAmt / 100.0);
    col += fx_bright(vec4(src.rgb, 1.0), thresh, 0.3).rgb * (highlightBoost / 100.0) * 0.5;
    col = cx_sat(col, 1.0 + saturation / 100.0);
    col.r *= 1.0 + warmth / 100.0 * 0.14; col.b *= 1.0 - warmth / 100.0 * 0.14;
    float alpha = max(src.a, clamp(fx_luma(glint) * 1.5, 0.0, 1.0) * (preserveAlpha / 100.0));
    if (glintOnly > 0.5) { col = glint; alpha = clamp(fx_luma(glint) * 1.6, 0.0, 1.0); }
    return vec4(max(col, vec3(0.0)), alpha);
}""",
 [("Diamond Sparkle",{"brightness":130,"threshold":42,"density":65,"colorVariance":55,"twinkleAmt":80}),
  ("Gold Glints",{"glintColor":"#ffc860","warmth":45,"brightness":120,"density":60}),
  ("Subtle Twinkle",{"brightness":48,"threshold":62,"size":42,"density":40}),
  ("Dense Stars",{"density":95,"size":52,"brightness":105,"rayCount":6}),
  ("Big Bursts",{"size":170,"brightness":150,"density":38,"coreAmt":75}),
  ("Rainbow Glint",{"colorVariance":95,"chromaAmt":14,"brightness":125,"rayCount":6}),
  ("Cool Crystal",{"glintColor":"#bfe8ff","warmth":-35,"colorVariance":40,"brightness":120}),
  ("Rotating Glints",{"rotationSpeed":28,"brightness":110,"twinkleAmt":70}),
  ("Diamond Shape",{"rayShape":2,"size":95,"brightness":115,"angle":45}),
  ("Ring Sparkles",{"ringAmt":75,"ringScale":1.7,"brightness":100}),
  ("Glint Only",{"glintOnly":True,"brightness":150,"density":75}),
  ("Warm Candle Glint",{"glintColor":"#ffb060","twinkleSpeed":5.5,"twinkleAmt":85,"warmth":50}),
  ("Sparse Elegant",{"density":24,"size":88,"brightness":135,"threshold":55})],
 margin=384, extra=STAR_HELPER + GLOW_HELPER)

effect("glitch-transition", "BCC Cross Glitch", "BCC Transitions",
 "Digital glitch transition: block displacement, RGB channel split, slice tears and data-moshing noise peak at the midpoint into the reveal layer.",
 [F("percentDone","Percent Done (%)",50,0,100), L("revealLayer","Layer to Reveal"),
  F("glitchAmount","Glitch Amount (%)",78,0,150), F("blockSize","Block Size (px)",34,4,160),
  F("blockDisplacement","Block Displacement (px)",64,0,300), F("rgbSplit","RGB Split (px)",16,0,90),
  A("rgbAngle","RGB Split Angle (deg)",90), F("sliceAmt","Slice Amount (%)",55,0,100),
  F("sliceHeight","Slice Height (px)",14,2,90), F("sliceOffset","Slice Offset (px)",72,0,320),
  F("noiseAmt","Digital Noise (%)",30,0,100), F("noiseScale","Noise Scale (px)",5,1,30),
  F("scanlineAmt","Scanline Amount (%)",24,0,100), F("colorShift","Color Shift (%)",35,0,100),
  F("datamoshAmt","Datamosh Amount (%)",28,0,100), F("pixelSortAmt","Pixel Sort Amount (%)",0,0,100),
  F("burstFreq","Burst Frequency (Hz)",7,1,30), F("burstDuty","Burst Duty (%)",55,5,100),
  F("midpoint","Midpoint (%)",50,10,90), F("peakWidth","Peak Width (%)",42,8,95),
  F("brightnessPeak","Brightness Peak (%)",16,0,150), F("saturationPeak","Saturation Peak (%)",22,-100,150),
  B("animateAuto","Auto Animate (clip length)",False), F("autoDuration","Auto Duration (s)",1.5,0.2,10),
  E("easing","Easing",["Linear","Smooth","Ease In","Ease Out","Stepped"],1),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100),
  B("reverse","Reverse Direction",False), F("seedOffset","Seed Offset",9,0,99),
  F("chromaBleed","Chroma Bleed (px)",6,0,40), F("tearAmt","Vertical Tear (%)",18,0,100),
  F("grainAmt","Grain Amount (%)",12,0,100)],
 r"""
vec4 cx_reveal(vec2 uv) {
    if (revealLayer_connected) return fx_straight(textureLod(revealLayer, cx_edge_uv(uv), 0.0));
    vec4 s = cx_straight(uv);
    return vec4(cx_sat(s.rgb, 1.45) * vec3(0.92, 1.05, 1.12), s.a);
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    float p = percentDone / 100.0;
    if (animateAuto > 0.5) p = clamp(aurea.time.x / max(autoDuration, 0.05), 0.0, 1.0);
    if (reverse > 0.5) p = 1.0 - p;
    int ez = int(floor(easing + 0.5));
    if (ez == 1) p = p * p * (3.0 - 2.0 * p);
    else if (ez == 2) p = p * p;
    else if (ez == 3) p = 1.0 - (1.0 - p) * (1.0 - p);
    else if (ez == 4) p = floor(p * 9.0) / 9.0;
    float mid = midpoint / 100.0;
    float bell = exp(-pow((p - mid) / max(peakWidth / 100.0, 0.04), 2.0));
    float burst = step(1.0 - burstDuty / 100.0, fx_hash(vec2(floor(t * burstFreq), seed + seedOffset)));
    float amt = bell * (glitchAmount / 100.0) * mix(0.35, 1.0, burst);
    float frame = floor(t * burstFreq);
    vec2 px = fx_px(uv);
    vec2 block = floor(px / max(blockSize, 2.0));
    float bh = fx_hash(block + vec2(frame + seedOffset, seed));
    vec2 blockOff = (fx_hash2(block + vec2(frame * 1.31 + seedOffset, seed * 2.0)) - 0.5) * blockDisplacement * step(0.45, bh);
    float sliceRow = floor(px.y / max(sliceHeight, 1.0));
    float sliceGate = step(1.0 - sliceAmt / 100.0 * 0.6, fx_hash(vec2(sliceRow, frame + seedOffset)));
    float sliceOff = (fx_hash(vec2(sliceRow * 1.7, frame + seedOffset)) - 0.5) * sliceOffset * sliceGate;
    vec2 off = (blockOff + vec2(sliceOff, 0.0)) * amt;
    if (tearAmt > 0.01) {
        float tearCol = floor(px.x / 90.0);
        float tearGate = step(1.0 - tearAmt / 100.0 * 0.4, fx_hash(vec2(tearCol, frame + seedOffset)));
        off.y += (fx_hash(vec2(tearCol * 2.3, frame)) - 0.5) * 130.0 * tearGate * amt;
    }
    vec2 guv = uv + fx_uv(off);
    float mixT = smoothstep(mid - 0.14, mid + 0.14, p);
    vec4 srcC = cx_straight(guv);
    vec4 revC = cx_reveal(guv);
    vec3 col = mix(srcC.rgb, revC.rgb, mixT);
    float alpha = mix(srcC.a, revC.a, mixT);
    if (rgbSplit > 0.01) {
        vec2 coff = fx_uv(fx_dir(rgbAngle) * rgbSplit * amt);
        col.r = mix(srcC.r, revC.r, mixT) * 0.25 + mix(cx_straight(guv + coff).r, cx_reveal(guv + coff).r, mixT) * 0.75;
        col.b = mix(srcC.b, revC.b, mixT) * 0.25 + mix(cx_straight(guv - coff).b, cx_reveal(guv - coff).b, mixT) * 0.75;
    }
    if (datamoshAmt > 0.01) {
        vec2 moshUv = uv + fx_uv(vec2(sin(px.y * 0.045 + t * 3.0), cos(px.x * 0.038 - t * 2.4)) * 26.0 * amt);
        vec3 mosh = mix(cx_straight(moshUv).rgb, cx_reveal(moshUv).rgb, mixT);
        col = mix(col, mosh, (datamoshAmt / 100.0) * bell * 0.75);
    }
    if (pixelSortAmt > 0.01) {
        vec3 sorted = col;
        float luma = fx_luma(col);
        sorted = mix(col, cx_straight(uv + fx_uv(vec2((luma - 0.5) * 190.0, 0.0))).rgb, 0.8);
        col = mix(col, sorted, (pixelSortAmt / 100.0) * bell);
    }
    if (chromaBleed > 0.01) {
        vec3 bleed = cx_straight(guv + fx_uv(vec2(chromaBleed * amt, 0.0))).rgb;
        col = mix(col, vec3(fx_luma(col)) + (bleed - vec3(fx_luma(bleed))) * 1.3, bell * 0.55);
    }
    col = cx_hue(col, (colorShift / 100.0) * bell * 1.9 * step(0.6, bh));
    col = cx_sat(col, 1.0 + (saturationPeak / 100.0) * bell);
    col *= 1.0 + (brightnessPeak / 100.0) * bell;
    float digi = step(1.0 - noiseAmt / 100.0 * 0.16 * bell, fx_hash(floor(px / max(noiseScale, 1.0)) + vec2(frame, seedOffset)));
    col = mix(col, fx_hash2(floor(px / max(noiseScale, 1.0)) + frame).xyx, digi * 0.85);
    float scan = 0.5 + 0.5 * sin(px.y * 3.14159265);
    col *= 1.0 - (1.0 - scan) * (scanlineAmt / 100.0) * bell * 0.6;
    col += cx_grain(uv, 1.5, floor(t * 24.0)) * (grainAmt / 100.0) * 0.18 * (0.3 + bell);
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, alpha, blendAmt / 100.0));
}""",
 [("Heavy Glitch",{"percentDone":50,"glitchAmount":115,"blockDisplacement":110,"rgbSplit":28,"sliceOffset":130}),
  ("Subtle Digital",{"percentDone":50,"glitchAmount":38,"blockSize":22,"rgbSplit":7,"noiseAmt":14}),
  ("RGB Split Fest",{"percentDone":50,"rgbSplit":52,"rgbAngle":90,"colorShift":65,"saturationPeak":55}),
  ("Slice Tears",{"percentDone":50,"sliceAmt":90,"sliceHeight":9,"sliceOffset":190,"blockDisplacement":25}),
  ("Datamosh Melt",{"percentDone":50,"datamoshAmt":85,"glitchAmount":70,"blockSize":52}),
  ("Pixel Sort",{"percentDone":50,"pixelSortAmt":85,"glitchAmount":55,"rgbSplit":12}),
  ("Blocky Corruption",{"percentDone":50,"blockSize":72,"blockDisplacement":150,"noiseAmt":55,"noiseScale":12}),
  ("Stepped Cut",{"percentDone":50,"easing":4,"burstFreq":12,"glitchAmount":95}),
  ("Scanline Signal",{"percentDone":50,"scanlineAmt":80,"chromaBleed":22,"tearAmt":55}),
  ("Auto Glitch",{"animateAuto":True,"autoDuration":1.1,"percentDone":50,"glitchAmount":105}),
  ("Vertical Tear",{"percentDone":50,"tearAmt":90,"sliceAmt":30,"rgbSplit":20}),
  ("Color Shift Chaos",{"percentDone":50,"colorShift":95,"saturationPeak":80,"brightnessPeak":45}),
  ("Minimal Peak",{"percentDone":50,"peakWidth":16,"glitchAmount":90,"midpoint":50})],
 margin=320)

effect("grunge", "BCC Film Grunge", "BCC Film Style",
 "Grunge film texture overlay: dirt, stains, scratches, hair, vignette, flicker and desaturated contrast for a distressed print.",
 [F("grungeAmount","Grunge Amount (%)",68,0,100), F("dirtAmount","Dirt Amount (%)",48,0,100),
  F("dirtSize","Dirt Size (px)",9,1,50), C("dirtColor","Dirt Color","#20160c"),
  F("stainAmount","Stain Amount (%)",38,0,100), F("stainScale","Stain Scale (px)",180,30,600),
  C("stainColor","Stain Color","#6a4a22"), F("scratchAmount","Scratch Amount (%)",42,0,100),
  F("scratchWidth","Scratch Width (px)",1.7,0.5,8), C("scratchColor","Scratch Color","#e8dcc2"),
  F("hairAmount","Hair Amount (%)",26,0,100), F("dustAmount","Dust Amount (%)",34,0,100),
  F("grainAmount","Grain Amount (%)",44,0,100), F("grainSize","Grain Size (px)",2.0,0.5,8),
  F("saturation","Saturation (%)",-38,-100,100), F("contrast","Contrast (%)",26,-60,100),
  F("brightness","Brightness (%)",-3,-60,80), F("fadeAmt","Fade Amount (%)",14,0,70),
  C("tintColor","Tint Color","#b89058"), F("tintAmount","Tint Amount (%)",26,0,100),
  F("vignetteAmt","Vignette Amount (%)",44,0,100), F("vignetteSize","Vignette Size (%)",68,10,150),
  F("flickerAmt","Flicker Amount (%)",18,0,100), F("flickerSpeed","Flicker Speed (Hz)",9,1,30),
  F("gateWeave","Gate Weave (px)",4,0,30), F("edgeBurn","Edge Burn (%)",22,0,100),
  C("edgeBurnColor","Edge Burn Color","#3a1c08"), F("waterDamage","Water Damage (%)",18,0,100),
  F("creaseAmt","Crease Amount (%)",12,0,100), F("textureScale","Texture Scale (px)",64,10,300),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100),
  F("detailKeep","Detail Keep (%)",35,0,100), F("softness","Softness (px)",2.5,0,24)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    float amt = grungeAmount / 100.0;
    vec2 weave = (fx_hash2(vec2(floor(t * 15.0), seed)) - 0.5) * gateWeave * amt;
    vec4 src = cx_straight(uv + fx_uv(weave));
    vec3 col = src.rgb;
    if (softness > 0.5) col = mix(col, fx_straight(cx_blur(uv, softness)).rgb, 0.5);
    col = mix(col, src.rgb, detailKeep / 100.0 * 0.4);
    col = cx_sat(col, 1.0 + saturation / 100.0 * amt);
    col = (col - 0.18) * (1.0 + contrast / 100.0 * amt) + 0.18 + brightness / 100.0 * 0.2;
    float luma = fx_luma(col);
    col = mix(col, tintColor.rgb * (0.28 + luma * 1.1), tintAmount / 100.0 * amt * 0.8);
    col = mix(col, col * (1.0 - fadeAmt / 180.0) + fadeAmt / 220.0, fadeAmt / 100.0 * amt);
    vec2 px = fx_px(uv);
    float tex = fx_fbm(px / max(textureScale, 4.0) + seed * 2.7, 4);
    col *= 1.0 - (tex - 0.5) * 0.5 * amt;
    float stain = fx_fbm(px / max(stainScale, 8.0) + seed * 5.1, 4);
    float stainMask = smoothstep(0.55, 0.82, stain) * (stainAmount / 100.0) * amt;
    col = mix(col, stainColor.rgb * (0.35 + luma), stainMask * 0.75);
    float water = smoothstep(0.6, 0.85, fx_fbm(px / 150.0 + vec2(31.0, seed), 3)) * (waterDamage / 100.0) * amt;
    col = mix(col, col * 1.3 + vec3(0.05, 0.04, 0.02), water * 0.7);
    float fr = floor(t * 10.0);
    vec2 cell = floor(px / max(dirtSize, 1.0));
    float spot = step(1.0 - dirtAmount / 100.0 * 0.06 * amt, fx_hash(cell + vec2(seed + fr * 0.41, fr * 0.67)));
    float shape = smoothstep(0.52, 0.16, length(fract(px / max(dirtSize, 1.0)) - 0.5));
    col = mix(col, dirtColor.rgb, spot * shape * 0.9);
    vec2 cell2 = floor(px / max(dirtSize * 0.42, 1.0));
    float dust = step(1.0 - dustAmount / 100.0 * 0.035 * amt, fx_hash(cell2 + vec2(fr, seed)));
    col = mix(col, vec3(0.82, 0.78, 0.68), dust * 0.55);
    for (int i = 0; i < 7; ++i) {
        float fi = float(i);
        float gate = step(1.0 - scratchAmount / 100.0 * 0.85 * amt, fx_hash(vec2(fi * 3.9 + seed, floor(fr / 5.0))));
        float sx = fx_hash(vec2(fi * 8.7 + seed, floor(fr / 5.0))) * aurea.region.z;
        float wob = sin(uv.y * 24.0 + fi * 6.0 + t * 2.6) * 2.4;
        float line = smoothstep(scratchWidth * 1.7, scratchWidth * 0.35, abs(px.x - sx - wob));
        float dash = step(0.22, fx_noise(vec2(uv.y * 30.0 + fi * 17.0, fr * 0.11)));
        col = mix(col, scratchColor.rgb, line * gate * dash * 0.85);
    }
    for (int i = 0; i < 4; ++i) {
        float fi = float(i);
        float gate = step(1.0 - hairAmount / 100.0 * 0.8 * amt, fx_hash(vec2(fi * 5.9 + seed, floor(t * 7.0))));
        vec2 hp = fx_hash2(vec2(fi * 12.0 + seed, floor(t * 7.0))) * aurea.region.zw;
        vec2 rel = px - hp;
        float curve = sin(rel.x * 0.021 + fi * 8.0) * 24.0 + rel.x * rel.x * 0.0015 * (fi - 1.5);
        float hair = smoothstep(3.4, 0.8, abs(rel.y - curve)) * smoothstep(280.0, 100.0, abs(rel.x));
        col = mix(col, vec3(0.05, 0.04, 0.03), hair * gate * 0.9);
    }
    if (creaseAmt > 0.01) {
        float crease = smoothstep(0.012, 0.0, abs(uv.x - 0.5 + sin(uv.y * 9.0 + seed) * 0.01));
        col += vec3(0.32, 0.3, 0.26) * crease * (creaseAmt / 100.0) * amt;
    }
    col *= 1.0 + (fx_noise(vec2(t * flickerSpeed, seed)) - 0.5) * (flickerAmt / 100.0) * amt;
    col += cx_grain(uv, grainSize, floor(t * 24.0)) * (grainAmount / 100.0) * amt * 0.21;
    vec2 vd = uv - 0.5; vd.x *= aurea.region.z / max(aurea.region.w, 1.0);
    float vig = smoothstep(vignetteSize / 200.0, vignetteSize / 100.0, length(vd));
    col *= 1.0 - vig * (vignetteAmt / 100.0) * amt;
    col = mix(col, edgeBurnColor.rgb, vig * vig * (edgeBurn / 100.0) * amt * 0.85);
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, src.a, blendAmt / 100.0));
}""",
 [("Distressed Print",{"grungeAmount":85,"dirtAmount":65,"stainAmount":55,"grainAmount":60,"vignetteAmt":58}),
  ("Light Grunge",{"grungeAmount":35,"dirtAmount":22,"scratchAmount":18,"grainAmount":26,"saturation":-18}),
  ("Sepia Decay",{"tintColor":"#c89858","tintAmount":55,"saturation":-72,"fadeAmt":32,"stainAmount":60}),
  ("Noir Grunge",{"saturation":-100,"contrast":45,"vignetteAmt":65,"grainAmount":65,"tintAmount":6}),
  ("Water Ruined",{"waterDamage":85,"stainAmount":70,"dirtAmount":55,"fadeAmt":28}),
  ("Scratch Heavy",{"scratchAmount":95,"scratchWidth":2.6,"hairAmount":60,"grungeAmount":80}),
  ("Edge Burned",{"edgeBurn":85,"vignetteAmt":60,"edgeBurnColor":"#200c04","grungeAmount":75}),
  ("Creased Photo",{"creaseAmt":80,"fadeAmt":26,"dustAmount":55,"vignetteAmt":40}),
  ("Flicker Reel",{"flickerAmt":60,"gateWeave":12,"grainAmount":55,"grungeAmount":78}),
  ("Muddy Stains",{"stainAmount":90,"stainScale":120,"stainColor":"#4a3012","dirtAmount":60}),
  ("Clean-ish Vintage",{"grungeAmount":42,"saturation":-22,"contrast":16,"grainAmount":30,"vignetteAmt":30}),
  ("Dust Storm",{"dustAmount":90,"dirtAmount":75,"dirtSize":6,"grungeAmount":82}),
  ("Maximum Decay",{"grungeAmount":100,"dirtAmount":85,"stainAmount":80,"scratchAmount":85,"grainAmount":80,"fadeAmt":40})],
 margin=96)

effect("halftone", "BCC Halftone", "BCC Art Looks",
 "Print halftone screen with CMYK/RGB dot patterns, screen angles, dot gain, paper colour and misregistration.",
 [F("dotSize","Dot Size (px)",9,3,48), E("halftoneType","Halftone Type",["CMYK","RGB","Monochrome","Duotone"],0),
  A("cyanAngle","Cyan Angle (deg)",15), A("magentaAngle","Magenta Angle (deg)",75),
  A("yellowAngle","Yellow Angle (deg)",0), A("blackAngle","Black Angle (deg)",45),
  F("dotGain","Dot Gain (%)",18,-40,80), F("dotSoftness","Dot Softness (%)",28,0,100),
  E("dotShape","Dot Shape",["Round","Square","Diamond","Line","Cross"],0),
  C("paperColor","Paper Color","#f4efe2"), F("paperAmt","Paper Amount (%)",72,0,100),
  C("inkColor","Ink Color","#14100c"), C("duoColor","Duotone Color","#2850a0"),
  F("brightness","Brightness (%)",4,-60,80), F("contrast","Contrast (%)",16,-60,100),
  F("saturation","Saturation (%)",10,-100,120), F("misregister","Misregistration (px)",1.2,0,24),
  F("moiresuppress","Moire Suppress (%)",30,0,100), F("preBlur","Pre Blur (px)",2,0,24),
  F("detailKeep","Detail Keep (%)",16,0,100), F("paperTexture","Paper Texture (%)",26,0,100),
  F("paperScale","Paper Scale (px)",3.5,1,24), F("inkBleed","Ink Bleed (%)",14,0,100),
  F("shadowBoost","Shadow Boost (%)",18,0,100), F("highlightKeep","Highlight Keep (%)",30,0,100),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100),
  F("rotationSpeed","Screen Rotation (deg/s)",0,-30,30), F("dotSizeAnim","Dot Size Animation (%)",0,0,100),
  F("vignetteAmt","Vignette Amount (%)",10,0,100), B("invertScreen","Invert Screen",False),
  F("gammaIn","Input Gamma",1.15,0.4,2.5)],
 r"""
float cx_dot(vec2 px, float angle, float size, float value) {
    vec2 gp = fx_rot(px, angle) / max(size, 1.0);
    vec2 cell = fract(gp) - 0.5;
    float dist;
    int ds = int(floor(dotShape + 0.5));
    if (ds == 1) dist = max(abs(cell.x), abs(cell.y)) * 1.35;
    else if (ds == 2) dist = (abs(cell.x) + abs(cell.y)) * 0.95;
    else if (ds == 3) dist = abs(cell.y) * 1.5;
    else if (ds == 4) dist = min(abs(cell.x), abs(cell.y)) * 1.6;
    else dist = length(cell) * 1.42;
    float radius = sqrt(clamp(value, 0.0, 1.0)) * (1.0 + dotGain / 100.0 * 0.45);
    float soft = 0.03 + dotSoftness / 100.0 * 0.3;
    return smoothstep(radius + soft, radius - soft, dist);
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = preBlur > 0.5 ? fx_straight(cx_blur(uv, preBlur)) : cx_straight(uv);
    vec3 colIn = pow(max(src.rgb, vec3(0.0)), vec3(gammaIn));
    colIn = cx_sat(colIn, 1.0 + saturation / 100.0);
    colIn = (colIn - 0.18) * (1.0 + contrast / 100.0) + 0.18 + brightness / 100.0 * 0.2;
    float luma = fx_luma(colIn);
    colIn *= 1.0 - (shadowBoost / 100.0) * (1.0 - smoothstep(0.0, 0.45, luma)) * 0.35;
    colIn = mix(colIn, vec3(1.0), (highlightKeep / 100.0) * smoothstep(0.75, 1.0, luma) * 0.35);
    vec2 px = fx_px(uv);
    float size = dotSize * (1.0 + (dotSizeAnim / 100.0) * 0.3 * sin(t * 2.4));
    float rot = radians(rotationSpeed) * t;
    vec2 mis = vec2(misregister, misregister * 0.6);
    int ht = int(floor(halftoneType + 0.5));
    vec3 printed;
    if (ht == 0) {
        float k = 1.0 - max(colIn.r, max(colIn.g, colIn.b));
        vec3 cmy = (vec3(1.0) - colIn - k) / max(1.0 - k, 0.05);
        float dc = cx_dot(px + mis, cyanAngle + rot, size, cmy.x);
        float dm = cx_dot(px - mis, magentaAngle + rot, size, cmy.y);
        float dy = cx_dot(px + vec2(-mis.y, mis.x), yellowAngle + rot, size, cmy.z);
        float dk = cx_dot(px, blackAngle + rot, size, k);
        printed = vec3(1.0);
        printed *= 1.0 - dc * vec3(0.92, 0.25, 0.12);
        printed *= 1.0 - dm * vec3(0.18, 0.9, 0.35);
        printed *= 1.0 - dy * vec3(0.06, 0.14, 0.95);
        printed *= 1.0 - dk * 0.96;
    } else if (ht == 1) {
        float dr = cx_dot(px + mis, cyanAngle + rot, size, colIn.r);
        float dg = cx_dot(px - mis, magentaAngle + rot, size, colIn.g);
        float db = cx_dot(px, blackAngle + rot, size, colIn.b);
        printed = vec3(dr, dg, db);
    } else if (ht == 3) {
        float d1 = cx_dot(px, blackAngle + rot, size, 1.0 - luma);
        float d2 = cx_dot(px + mis, cyanAngle + rot, size, clamp(1.0 - luma * 1.5, 0.0, 1.0));
        printed = mix(vec3(1.0), inkColor.rgb, d1);
        printed = mix(printed, duoColor.rgb, d2 * 0.75);
    } else {
        float d1 = cx_dot(px, blackAngle + rot, size, 1.0 - luma);
        printed = mix(vec3(1.0), inkColor.rgb, d1);
    }
    if (invertScreen > 0.5) printed = vec3(1.0) - printed;
    if (inkBleed > 0.01) {
        float bleed = fx_noise(px / max(size, 1.0) + seed);
        printed *= 1.0 - (bleed - 0.5) * (inkBleed / 100.0) * 0.5;
    }
    vec3 col = mix(printed, paperColor.rgb * printed * 1.55, paperAmt / 100.0 * 0.72);
    float paper = fx_fbm(px / max(paperScale, 0.5), 3);
    col *= 1.0 + (paper - 0.5) * (paperTexture / 100.0) * 0.32;
    col = mix(col, src.rgb, detailKeep / 100.0 * 0.5);
    if (moiresuppress > 0.01) {
        vec3 soft = fx_straight(cx_blur(uv, 1.6)).rgb;
        col = mix(col, mix(col, soft, 0.35), moiresuppress / 100.0 * 0.4);
    }
    vec2 vd = uv - 0.5;
    col *= 1.0 - smoothstep(0.32, 0.92, length(vd)) * (vignetteAmt / 100.0);
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, src.a, blendAmt / 100.0));
}""",
 [("Newsprint CMYK",{"dotSize":11,"paperColor":"#e9e2cf","misregister":2.2,"dotGain":32,"paperTexture":42}),
  ("Comic RGB",{"halftoneType":1,"dotSize":10,"saturation":45,"contrast":26,"paperAmt":35}),
  ("Mono Poster",{"halftoneType":2,"dotSize":13,"contrast":34,"inkColor":"#0c0c0c"}),
  ("Blue Duotone",{"halftoneType":3,"duoColor":"#1c46b8","dotSize":10,"paperColor":"#eef0e6"}),
  ("Fine Magazine",{"dotSize":5.5,"dotSoftness":42,"misregister":0.4,"detailKeep":30}),
  ("Coarse Pop Art",{"dotSize":24,"saturation":65,"contrast":32,"dotGain":10}),
  ("Square Dots",{"dotShape":1,"dotSize":12,"halftoneType":0}),
  ("Line Screen",{"dotShape":3,"dotSize":8,"halftoneType":2,"contrast":28}),
  ("Misregistered Print",{"misregister":9,"dotSize":12,"paperTexture":50,"inkBleed":45}),
  ("Inverted Screen",{"invertScreen":True,"halftoneType":2,"paperAmt":20}),
  ("Rotating Screen",{"rotationSpeed":9,"dotSize":10,"dotSizeAnim":45}),
  ("Sepia Halftone",{"halftoneType":3,"inkColor":"#3a2410","duoColor":"#a06828","paperColor":"#ecd9ae"}),
  ("Diamond Dots",{"dotShape":2,"dotSize":13,"saturation":30})],
 margin=96)

effect("laser-beam", "BCC Laser Beam", "BCC Lights",
 "Laser beam between two points with hot core, coloured glow, atmospheric scatter, impact flare, sparks and flicker.",
 [P("startPoint","Start Point",[0.14,0.78]), P("endPoint","End Point",[0.86,0.24]),
  F("beamWidth","Beam Width (px)",5,0.5,40), C("beamColor","Beam Color","#ff2a1e"),
  C("coreColor","Core Color","#ffffff"), F("coreAmt","Core Amount (%)",85,0,150),
  F("glowWidth","Glow Width (px)",34,2,220), F("glowAmt","Glow Amount (%)",75,0,250),
  F("intensity","Intensity (%)",115,0,300), F("falloff","Falloff (%)",58,0,100),
  F("atmosphere","Atmosphere Scatter (%)",34,0,100), F("impactAmt","Impact Flare (%)",65,0,250),
  F("impactSize","Impact Size (px)",54,4,300), F("sourceAmt","Source Glow (%)",45,0,200),
  F("sparkAmt","Spark Amount (%)",38,0,100), F("sparkSize","Spark Size (px)",2.6,0.5,10),
  F("sparkSpeed","Spark Speed (x)",1.4,0,5), F("flickerAmt","Flicker Amount (%)",22,0,100),
  F("flickerSpeed","Flicker Speed (Hz)",17,1,40), F("pulseAmt","Pulse Amount (%)",16,0,100),
  F("pulseSpeed","Pulse Speed (Hz)",2.2,0,10), F("beamNoise","Beam Noise (%)",14,0,100),
  F("noiseScale","Noise Scale (px)",70,10,400), F("taperStart","Taper Start (%)",25,0,100),
  F("taperEnd","Taper End (%)",55,0,100), F("secondBeamAmt","Second Beam Amount (%)",0,0,100),
  P("secondEnd","Second Beam End",[0.78,0.72]), C("secondColor","Second Beam Color","#2a9aff"),
  F("smokeAmt","Smoke Amount (%)",16,0,100), F("smokeScale","Smoke Scale (px)",130,20,500),
  E("blendMode","Blend Mode",BLEND,1), F("blendAmt","Blend Amount (%)",100,0,100),
  F("sourceOpacity","Source Opacity (%)",100,0,100), B("beamOnly","Beam Only View",False)],
 r"""
float cx_seg_dist(vec2 p, vec2 a, vec2 b, out float along) {
    vec2 pa = p - a; vec2 ba = b - a;
    along = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-5), 0.0, 1.0);
    return length(pa - ba * along);
}
vec3 cx_beam(vec2 uv, vec2 a, vec2 b, vec3 color, float t) {
    vec2 px = fx_px(uv); vec2 apx = fx_px(a); vec2 bpx = fx_px(b);
    float along;
    float dist = cx_seg_dist(px, apx, bpx, along);
    float taper = mix(1.0 - taperStart / 130.0, 1.0 - taperEnd / 130.0, along);
    float noise = 1.0 + (fx_noise(vec2(along * 2600.0 / max(noiseScale, 4.0), t * 7.0 + seed)) - 0.5) * (beamNoise / 100.0) * 1.6;
    float w = max(beamWidth * taper * noise, 0.3);
    float core = exp(-pow(dist / w, 2.0) * 2.4);
    float glow = exp(-pow(dist / max(glowWidth * taper, 1.0), 2.0) * mix(0.8, 3.2, falloff / 100.0));
    float scatter = exp(-dist / max(glowWidth * 3.2, 1.0)) * (atmosphere / 100.0);
    vec3 col = color * (glow * (glowAmt / 100.0) + scatter * 0.55);
    col += mix(color, coreColor.rgb, coreAmt / 100.0) * core * 1.9;
    float impact = exp(-pow(length(px - bpx) / max(impactSize, 1.0), 2.0) * 2.0);
    col += mix(color, coreColor.rgb, 0.65) * impact * (impactAmt / 100.0) * 1.5;
    float source = exp(-pow(length(px - apx) / max(impactSize * 0.7, 1.0), 2.0) * 2.0);
    col += color * source * (sourceAmt / 100.0);
    // Impact star streaks.
    vec2 rel = px - bpx;
    float streak = exp(-abs(rel.y) * 0.16) * exp(-abs(rel.x) / max(impactSize * 2.6, 1.0))
                 + exp(-abs(rel.x) * 0.16) * exp(-abs(rel.y) / max(impactSize * 2.6, 1.0));
    col += color * streak * (impactAmt / 100.0) * 0.55;
    return col * (intensity / 100.0);
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    float flick = 1.0 + (fx_noise(vec2(t * flickerSpeed, seed)) - 0.5) * (flickerAmt / 100.0) * 1.3;
    float pulse = 1.0 + (pulseAmt / 100.0) * 0.4 * sin(t * pulseSpeed * 6.2831853);
    vec3 beam = cx_beam(uv, startPoint, endPoint, beamColor.rgb, t) * flick * pulse;
    if (secondBeamAmt > 0.01) beam += cx_beam(uv, startPoint, secondEnd, secondColor.rgb, t + 3.7) * (secondBeamAmt / 100.0) * flick;
    if (sparkAmt > 0.01) {
        vec2 px = fx_px(uv);
        vec2 ep = fx_px(endPoint);
        vec2 rel = px - ep;
        vec2 cell = floor((rel + vec2(0.0, t * sparkSpeed * 130.0)) / max(sparkSize * 3.0, 1.0));
        float spark = step(1.0 - sparkAmt / 100.0 * 0.09, fx_hash(cell + seed));
        float sparkMask = spark * exp(-length(rel) / max(impactSize * 2.4, 1.0));
        beam += mix(beamColor.rgb, vec3(1.0, 0.75, 0.3), 0.55) * sparkMask * 2.4;
    }
    if (smokeAmt > 0.01) {
        float smoke = fx_fbm(fx_px(uv) / max(smokeScale, 8.0) + vec2(0.0, t * 0.22), 4);
        float beamNear = clamp(fx_luma(beam) * 1.4, 0.0, 1.0);
        beam += beamColor.rgb * smoothstep(0.45, 0.85, smoke) * beamNear * (smokeAmt / 100.0) * 0.7;
    }
    vec3 col = fx_blend(src.rgb * (sourceOpacity / 100.0), clamp(src.rgb + beam, 0.0, 3.5), blendMode);
    col = mix(src.rgb, col, blendAmt / 100.0);
    float alpha = max(src.a, clamp(fx_luma(beam) * 1.6, 0.0, 1.0));
    if (beamOnly > 0.5) { col = beam; alpha = clamp(fx_luma(beam) * 1.7, 0.0, 1.0); }
    return vec4(max(col, vec3(0.0)), alpha);
}""",
 [("Red Blaster",{"beamColor":"#ff2015","intensity":145,"impactAmt":95,"sparkAmt":60}),
  ("Blue Saber Beam",{"beamColor":"#2a9aff","beamWidth":7,"glowWidth":46,"flickerAmt":10}),
  ("Green Cutting Laser",{"beamColor":"#2aff5a","beamWidth":2.6,"glowWidth":20,"impactAmt":110,"sparkAmt":85}),
  ("Thin Precision",{"beamWidth":1.8,"glowWidth":12,"intensity":105,"atmosphere":12}),
  ("Thick Cannon",{"beamWidth":13,"glowWidth":85,"intensity":165,"impactSize":95,"pulseAmt":45}),
  ("Dual Beams",{"secondBeamAmt":90,"beamColor":"#ff2a6a","secondColor":"#2ad8ff"}),
  ("Flicker Unstable",{"flickerAmt":80,"flickerSpeed":26,"beamNoise":55,"intensity":140}),
  ("Pulsing Charge",{"pulseAmt":85,"pulseSpeed":3.2,"intensity":150,"impactAmt":90}),
  ("Smoky Atmosphere",{"smokeAmt":80,"atmosphere":85,"glowWidth":70,"beamColor":"#ff7a2a"}),
  ("Diagonal Slash",{"startPoint":[0.08,0.16],"endPoint":[0.92,0.84],"beamColor":"#c84aff"}),
  ("Beam Only",{"beamOnly":True,"intensity":160,"impactAmt":110}),
  ("White Hot",{"beamColor":"#dfeaff","coreAmt":130,"intensity":175,"glowWidth":58}),
  ("Spark Shower",{"sparkAmt":100,"sparkSize":3.6,"sparkSpeed":2.4,"impactAmt":130})],
 margin=320)

effect("lens-blur", "BCC Lens Blur", "BCC Blur & Sharpen",
 "Optical lens blur with shaped aperture bokeh, highlight blooming, depth-aware focus and chromatic fringing.",
 [F("blurRadius","Blur Radius (px)",30,0,220), E("apertureShape","Aperture Shape",["Disc","Hexagon","Octagon","Square","Triangle","Heart"],0),
  A("apertureRotation","Aperture Rotation (deg)",0), F("highlightBoost","Highlight Boost (%)",55,0,300),
  F("highlightThresh","Highlight Threshold (%)",52,0,100), F("bokehBrightness","Bokeh Brightness (%)",38,0,200),
  F("edgeBrightness","Edge Brightness (%)",28,0,100), F("gammaCorrect","Gamma Correction",1.9,0.4,3.2),
  L("depthLayer","Depth Map Layer"), F("focusDistance","Focus Distance (%)",50,0,100),
  F("focusRange","Focus Range (%)",32,2,100), B("useDepth","Use Depth Map",False),
  P("focusPoint","Focus Point",[0.5,0.5]), F("tiltShiftAmt","Tilt-Shift Amount (%)",0,0,100),
  F("tiltBand","Tilt Band (%)",34,4,100), A("tiltAngle","Tilt Angle (deg)",0),
  F("chromaAmt","Chromatic Fringe (px)",3,0,40), F("vignetteBlur","Vignette Blur Boost (%)",18,0,200),
  F("saturation","Saturation (%)",6,-100,100), F("brightness","Brightness (%)",2,-60,80),
  F("contrast","Contrast (%)",4,-60,80), F("bloomAmt","Bloom Amount (%)",18,0,200),
  F("bloomRadius","Bloom Radius (px)",48,2,240), C("bloomColor","Bloom Color","#ffffff"),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100),
  F("detailKeep","Detail Keep (%)",14,0,100), F("noiseAmt","Noise Amount (%)",0,0,100),
  F("foregroundBlur","Foreground Blur (%)",70,0,200), F("backgroundBlur","Background Blur (%)",115,0,250),
  F("catEye","Cat-Eye Bokeh (%)",18,0,100), F("swirlAmt","Swirl Amount (%)",0,0,100)],
 r"""
vec2 cx_bokeh_off(int i, int taps, float rot) {
    float t = (float(i) + 0.5) / float(taps);
    float a = float(i) * 2.39996323 + rot;
    float r = sqrt(t);
    int shape = int(floor(apertureShape + 0.5));
    if (shape > 0) {
        float sides = shape == 1 ? 6.0 : (shape == 2 ? 8.0 : (shape == 3 ? 4.0 : (shape == 4 ? 3.0 : 5.0)));
        float sector = 6.2831853 / sides;
        float m = mod(a, sector) - sector * 0.5;
        r *= cos(sector * 0.5) / max(cos(m), 0.25);
        if (shape == 5) r *= 0.82 + 0.3 * sin(a * 2.0);
    }
    return vec2(cos(a), sin(a)) * r;
}
vec4 cx_core(vec2 uv) {
    vec4 src = cx_straight(uv);
    float coc = 1.0;
    if (useDepth > 0.5) {
        float depth;
        if (depthLayer_connected) depth = fx_luma(fx_straight(textureLod(depthLayer, cx_edge_uv(uv), 0.0)).rgb);
        else depth = 1.0 - clamp(length((uv - focusPoint) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0)) * 1.5, 0.0, 1.0);
        float fd = focusDistance / 100.0;
        float signedCoc = (depth - fd) / max(focusRange / 100.0, 0.02);
        coc = clamp(abs(signedCoc), 0.0, 1.6);
        coc *= signedCoc < 0.0 ? foregroundBlur / 100.0 : backgroundBlur / 100.0;
    }
    if (tiltShiftAmt > 0.01) {
        vec2 d = fx_rot(uv - focusPoint, -tiltAngle);
        float band = smoothstep(tiltBand / 200.0, tiltBand / 100.0, abs(d.y));
        coc = mix(coc, band * 1.35, tiltShiftAmt / 100.0);
    }
    vec2 vd = uv - 0.5;
    float radius = blurRadius * coc * (1.0 + (vignetteBlur / 100.0) * smoothstep(0.15, 0.65, length(vd)));
    vec3 col;
    float alpha = src.a;
    if (radius < 0.6) {
        col = src.rgb;
    } else {
        int taps = cx_taps();
        vec3 sum = vec3(0.0); float wsum = 0.0; float asum = 0.0;
        vec2 swirl = vec2(-vd.y, vd.x) * (swirlAmt / 100.0) * 0.35;
        for (int i = 0; i < 64; ++i) {
            if (i >= taps) break;
            vec2 off = cx_bokeh_off(i, taps, apertureRotation + atan(swirl.y, swirl.x + 0.001) * (swirlAmt / 100.0));
            off.x *= 1.0 - (catEye / 100.0) * abs(vd.x) * 0.55;
            vec2 suv = uv + fx_uv(off * radius) + swirl * length(off) * 0.12;
            vec4 smp = cx_straight(suv);
            float hi = smoothstep(highlightThresh / 100.0, 1.0, fx_luma(smp.rgb));
            float edgeW = 0.72 + (edgeBrightness / 100.0) * length(off) * 1.15;
            float w = edgeW * (1.0 + hi * (highlightBoost / 100.0) * 2.2 + hi * (bokehBrightness / 100.0));
            sum += pow(max(smp.rgb, vec3(0.0)), vec3(gammaCorrect)) * w;
            asum += smp.a * w; wsum += w;
        }
        col = pow(max(sum / max(wsum, 1e-5), vec3(0.0)), vec3(1.0 / max(gammaCorrect, 0.1)));
        alpha = clamp(asum / max(wsum, 1e-5), 0.0, 1.0);
    }
    col = mix(col, src.rgb, detailKeep / 100.0 * 0.45 * (1.0 - clamp(coc, 0.0, 1.0)));
    if (chromaAmt > 0.01) {
        vec2 coff = fx_uv(normalize(vd + vec2(0.0001)) * chromaAmt * clamp(coc, 0.0, 1.0));
        col.r = mix(col.r, cx_straight(uv + coff).r, 0.5);
        col.b = mix(col.b, cx_straight(uv - coff).b, 0.5);
    }
    if (bloomAmt > 0.01) {
        vec3 hi = fx_straight(cx_blur(uv, bloomRadius)).rgb;
        col += fx_bright(vec4(hi, 1.0), highlightThresh / 100.0, 0.32).rgb * bloomColor.rgb * (bloomAmt / 100.0);
    }
    col = cx_sat(col, 1.0 + saturation / 100.0);
    col = (col - 0.18) * (1.0 + contrast / 100.0) + 0.18 + brightness / 100.0 * 0.2;
    col += cx_grain(uv, 1.5, floor(cx_time() * 24.0)) * (noiseAmt / 100.0) * 0.15;
    vec3 blended = fx_blend(src.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(src.rgb, blended, blendAmt / 100.0), mix(src.a, alpha, blendAmt / 100.0));
}""",
 [("Creamy Bokeh",{"blurRadius":44,"highlightBoost":85,"bokehBrightness":60,"edgeBrightness":42}),
  ("Hexagon Aperture",{"apertureShape":1,"blurRadius":52,"highlightBoost":95,"apertureRotation":12}),
  ("Octagon Lens",{"apertureShape":2,"blurRadius":48,"highlightBoost":80}),
  ("Square Bokeh",{"apertureShape":3,"blurRadius":46,"apertureRotation":20}),
  ("Tilt-Shift Mini",{"tiltShiftAmt":92,"tiltBand":30,"blurRadius":58,"saturation":42}),
  ("Depth Focus",{"useDepth":True,"focusDistance":52,"focusRange":26,"blurRadius":66}),
  ("Foreground Melt",{"useDepth":True,"foregroundBlur":170,"backgroundBlur":55,"blurRadius":60,"focusDistance":62}),
  ("Swirly Petzval",{"swirlAmt":85,"blurRadius":50,"vignetteBlur":120,"catEye":55}),
  ("Cat-Eye Corners",{"catEye":90,"blurRadius":56,"vignetteBlur":90}),
  ("Subtle Soft",{"blurRadius":13,"highlightBoost":25,"detailKeep":45}),
  ("Dream Bloom",{"blurRadius":38,"bloomAmt":80,"bloomRadius":85,"brightness":9,"highlightBoost":110}),
  ("Heart Bokeh",{"apertureShape":5,"blurRadius":54,"highlightBoost":100,"bokehBrightness":70}),
  ("Extreme Defocus",{"blurRadius":130,"highlightBoost":120,"gammaCorrect":2.4})],
 margin=320)

effect("lens-flare", "BCC Lens Flare", "BCC Lights",
 "Photographic lens flare: hot spot, ghost reflections along the optical axis, halo ring, streaks, iris blades and chromatic fringing.",
 [P("lightPos","Light Position",[0.72,0.28]), F("brightness","Brightness (%)",105,0,350),
  F("scale","Flare Scale (x)",1.1,0.1,4), C("flareColor","Flare Color","#ffd9a8"),
  F("colorizeAmt","Colorize Amount (%)",42,0,100), F("hotSpotAmt","Hot Spot Amount (%)",85,0,250),
  F("hotSpotSize","Hot Spot Size (px)",64,4,320), F("ghostAmt","Ghost Amount (%)",62,0,220),
  I("ghostCount","Ghost Count",7,1,14), F("ghostSize","Ghost Size (px)",72,6,360),
  F("ghostSpread","Ghost Spread (%)",78,0,160), F("ghostSaturation","Ghost Saturation (%)",55,0,150),
  F("haloAmt","Halo Amount (%)",48,0,220), F("haloRadius","Halo Radius (px)",190,20,700),
  F("haloWidth","Halo Width (px)",26,2,160), C("haloColor","Halo Color","#7ab8ff"),
  F("streakAmt","Streak Amount (%)",38,0,200), F("streakLength","Streak Length (px)",260,10,900),
  A("streakAngle","Streak Angle (deg)",90), F("irisAmt","Iris Blades Amount (%)",30,0,150),
  I("irisBlades","Iris Blades",6,3,12), A("irisRotation","Iris Rotation (deg)",12),
  F("chromaAmt","Chromatic Fringe (px)",6,0,50), F("flickerAmt","Flicker Amount (%)",8,0,100),
  F("flickerSpeed","Flicker Speed (Hz)",6,1,30), F("occlusionAmt","Occlusion Amount (%)",55,0,100),
  F("sourceOpacity","Source Opacity (%)",100,0,100), E("blendMode","Blend Mode",BLEND,1),
  F("blendAmt","Blend Amount (%)",100,0,100), B("flareOnly","Flare Only View",False),
  F("warmth","Warmth (%)",22,-100,100), F("saturation","Saturation (%)",10,-100,120),
  F("diffusion","Diffusion (%)",8,0,100), F("detailKeep","Detail Keep (%)",55,0,100)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    vec3 base = src.rgb;
    if (diffusion > 0.01) base = mix(base, fx_straight(cx_blur(uv, 8.0)).rgb, diffusion / 100.0 * 0.6);
    base = mix(base, src.rgb, detailKeep / 100.0 * 0.4);
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 px = fx_px(uv);
    vec2 lp = fx_px(lightPos);
    vec2 centerPx = aurea.region.zw * 0.5;
    float flick = 1.0 + (fx_noise(vec2(t * flickerSpeed, seed)) - 0.5) * (flickerAmt / 100.0);
    float occl = 1.0;
    if (occlusionAmt > 0.01) {
        float srcAtLight = fx_luma(cx_straight(lightPos).rgb);
        occl = mix(1.0, clamp(0.25 + srcAtLight * 1.5, 0.12, 1.0), occlusionAmt / 100.0);
    }
    vec3 flare = vec3(0.0);
    vec2 rel = px - lp;
    float dist = length(rel);
    float hot = exp(-pow(dist / max(hotSpotSize * scale, 1.0), 2.0) * 2.2);
    float hotCore = exp(-pow(dist / max(hotSpotSize * scale * 0.32, 1.0), 2.0) * 2.6);
    vec3 tint = mix(vec3(1.0), flareColor.rgb * 1.65, colorizeAmt / 100.0);
    flare += tint * (hot * 0.85 + hotCore * 1.7) * (hotSpotAmt / 100.0);
    // Ghosts along axis through frame center.
    int ghosts = int(floor(ghostCount + 0.5));
    for (int i = 0; i < 14; ++i) {
        if (i >= ghosts) break;
        float fi = float(i);
        float frac = (fi + 1.0) / float(ghosts + 1);
        vec2 gp = mix(lp, centerPx + (centerPx - lp) * 1.15, frac * (ghostSpread / 100.0) * 1.35);
        float gsize = ghostSize * scale * (0.45 + fx_hash(vec2(fi * 3.3, seed)) * 1.15);
        float gd = length(px - gp);
        float disc = smoothstep(gsize, gsize * 0.72, gd);
        float ringEdge = smoothstep(gsize * 0.55, gsize * 0.92, gd) * disc;
        vec3 gcol = fx_hsv2rgb(vec3(fract(0.55 + fi * 0.11 + seed * 0.01), clamp(ghostSaturation / 100.0, 0.0, 1.0) * 0.75, 1.0));
        gcol = mix(gcol, flareColor.rgb, colorizeAmt / 100.0 * 0.45);
        flare += gcol * (disc * 0.16 + ringEdge * 0.5) * (ghostAmt / 100.0) * (1.15 - frac * 0.55);
    }
    float haloDist = abs(dist - haloRadius * scale);
    float halo = exp(-pow(haloDist / max(haloWidth, 1.0), 2.0) * 2.0);
    flare += mix(haloColor.rgb, flareColor.rgb, colorizeAmt / 100.0 * 0.5) * halo * (haloAmt / 100.0) * 0.75;
    if (streakAmt > 0.01) {
        vec2 dir = fx_dir(streakAngle);
        float along = abs(dot(rel, dir));
        float across = abs(dot(rel, vec2(-dir.y, dir.x)));
        float streak = exp(-across * 0.11) * exp(-along / max(streakLength * scale, 1.0) * 1.8);
        flare += tint * streak * (streakAmt / 100.0) * 1.15;
    }
    if (irisAmt > 0.01) {
        float ang = atan(rel.y, rel.x) + irisRotation;
        float blades = 0.5 + 0.5 * cos(ang * float(max(irisBlades, 3)));
        float iris = pow(blades, 3.0) * exp(-pow(dist / max(hotSpotSize * scale * 2.3, 1.0), 2.0));
        flare += tint * iris * (irisAmt / 100.0) * 0.85;
    }
    if (chromaAmt > 0.01) {
        vec2 coff = normalize(rel + vec2(0.001)) * chromaAmt;
        float haloR = exp(-pow(abs(length(px + coff - lp) - haloRadius * scale) / max(haloWidth, 1.0), 2.0) * 2.0);
        float haloB = exp(-pow(abs(length(px - coff - lp) - haloRadius * scale) / max(haloWidth, 1.0), 2.0) * 2.0);
        flare.r += haloR * (haloAmt / 100.0) * 0.35;
        flare.b += haloB * (haloAmt / 100.0) * 0.35;
    }
    flare *= (brightness / 100.0) * flick * occl;
    vec3 col = fx_blend(base * (sourceOpacity / 100.0), clamp(base + flare, 0.0, 3.5), blendMode);
    col = mix(base, col, blendAmt / 100.0);
    col = cx_sat(col, 1.0 + saturation / 100.0);
    col.r *= 1.0 + warmth / 100.0 * 0.15; col.b *= 1.0 - warmth / 100.0 * 0.15;
    float alpha = max(src.a, clamp(fx_luma(flare) * 1.5, 0.0, 1.0));
    if (flareOnly > 0.5) { col = flare; alpha = clamp(fx_luma(flare) * 1.6, 0.0, 1.0); }
    return vec4(max(col, vec3(0.0)), alpha);
}""",
 [("Golden Sunset",{"lightPos":[0.78,0.3],"flareColor":"#ffb050","warmth":55,"brightness":130,"ghostAmt":75}),
  ("Blue Anamorphic",{"flareColor":"#6ab8ff","haloColor":"#4a9aff","streakAmt":95,"streakLength":520,"warmth":-40,"colorizeAmt":70}),
  ("Subtle Natural",{"brightness":55,"ghostAmt":32,"haloAmt":24,"streakAmt":14,"hotSpotAmt":55}),
  ("Big Blockbuster",{"scale":1.7,"brightness":165,"ghostCount":11,"ghostSize":105,"haloRadius":300,"streakAmt":70}),
  ("Iris Star",{"irisAmt":110,"irisBlades":8,"hotSpotAmt":110,"brightness":130}),
  ("Rainbow Ghosts",{"ghostSaturation":130,"ghostAmt":105,"ghostCount":12,"colorizeAmt":12}),
  ("Corner Flare",{"lightPos":[0.06,0.08],"brightness":140,"ghostSpread":105,"streakAmt":55}),
  ("Center Blast",{"lightPos":[0.5,0.5],"brightness":180,"hotSpotSize":110,"haloRadius":260}),
  ("Flicker Flare",{"flickerAmt":65,"flickerSpeed":13,"brightness":135}),
  ("Flare Only",{"flareOnly":True,"brightness":155,"ghostAmt":90}),
  ("Cool Moon Flare",{"flareColor":"#bcd8ff","haloColor":"#8ab8ff","warmth":-55,"brightness":95,"saturation":-12}),
  ("Warm Vintage",{"flareColor":"#ff9a48","warmth":70,"ghostSaturation":80,"diffusion":32,"brightness":115}),
  ("Tiny Sparkle Flare",{"scale":0.45,"hotSpotSize":30,"ghostSize":34,"brightness":120,"streakAmt":60})],
 margin=512)

effect("light-leaks", "BCC Light Leaks", "BCC Lights",
 "Film light leaks: coloured organic blobs and streaks bleeding from frame edges with flicker, grain and warm/cool palettes.",
 [F("leakAmount","Leak Amount (%)",72,0,250), E("leakStyle","Leak Style",["Edge Blobs","Corner Wash","Streaks","Full Frame","Bokeh Orbs"],0),
  C("colorA","Color A","#ff8a3a"), C("colorB","Color B","#ff3a6a"),
  C("colorC","Color C","#ffd76a"), F("colorBalance","Color Balance (%)",50,0,100),
  F("leakScale","Leak Scale (px)",260,40,900), F("edgeBias","Edge Bias (%)",62,0,100),
  P("leakCenter","Leak Center",[0.88,0.22]), F("softness","Softness (%)",58,0,100),
  F("flickerAmt","Flicker Amount (%)",24,0,100), F("flickerSpeed","Flicker Speed (Hz)",3.4,0,16),
  F("driftAmt","Drift Amount (%)",30,0,100), F("driftSpeed","Drift Speed (x)",0.6,0,4),
  F("streakAmt","Streak Amount (%)",26,0,100), A("streakAngle","Streak Angle (deg)",24),
  F("orbCount","Orb Count",7,1,20), F("orbSize","Orb Size (px)",90,10,420),
  F("grainAmount","Grain Amount (%)",20,0,100), F("grainSize","Grain Size (px)",1.8,0.5,8),
  F("warmth","Warmth (%)",28,-100,100), F("saturation","Saturation (%)",16,-100,130),
  F("brightness","Brightness (%)",3,-60,80), F("contrast","Contrast (%)",6,-60,80),
  F("vignetteAmt","Vignette Amount (%)",16,0,100), E("blendMode","Blend Mode",BLEND,3),
  F("blendAmt","Blend Amount (%)",100,0,100), B("leakOnly","Leak Only View",False),
  F("sourceOpacity","Source Opacity (%)",100,0,100), F("detailKeep","Detail Keep (%)",50,0,100),
  F("diffusion","Diffusion (%)",14,0,100), F("halationAmt","Halation Amount (%)",18,0,100)],
 r"""
vec3 cx_leak_field(vec2 uv, float t) {
    vec2 px = fx_px(uv);
    vec2 drift = vec2(sin(t * driftSpeed * 0.7 + seed), cos(t * driftSpeed * 0.53 + seed * 2.0)) * (driftAmt / 100.0) * 0.16;
    int style = int(floor(leakStyle + 0.5));
    float field = 0.0;
    float hueMix = 0.0;
    if (style == 1) {
        vec2 d = (uv - leakCenter - drift) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        field = exp(-dot(d, d) * mix(1.2, 5.0, softness / 100.0));
        hueMix = clamp(length(d) * 1.6, 0.0, 1.0);
    } else if (style == 2) {
        vec2 rp = fx_rot(px, streakAngle);
        float bands = fx_fbm(vec2(rp.x / max(leakScale, 8.0), rp.y / 34.0) + vec2(t * driftSpeed * 0.24, seed), 4);
        field = smoothstep(0.42, 0.92, bands);
        hueMix = bands;
    } else if (style == 3) {
        field = fx_fbm(px / max(leakScale, 8.0) + drift * 4.0 + seed * 3.1, 4);
        field = smoothstep(0.32, 0.95, field);
        hueMix = fx_fbm(px / max(leakScale * 0.6, 8.0) + seed * 7.0, 3);
    } else if (style == 4) {
        int orbs = int(floor(orbCount + 0.5));
        for (int i = 0; i < 20; ++i) {
            if (i >= orbs) break;
            float fi = float(i);
            vec2 op = fx_hash2(vec2(fi * 3.7 + seed, seed * 2.0)) + drift * (0.5 + fi * 0.05);
            float osize = orbSize * (0.45 + fx_hash(vec2(fi * 7.1, seed)) * 1.2);
            float od = length(px - fx_px(op));
            float orb = smoothstep(osize, osize * mix(0.25, 0.85, softness / 100.0), od);
            field = max(field, orb);
            hueMix = mix(hueMix, fract(fi * 0.23), orb);
        }
    } else {
        float blobs = fx_fbm(px / max(leakScale, 8.0) + drift * 3.0 + seed * 4.3, 4);
        float edgeDist = min(min(uv.x, 1.0 - uv.x) * aurea.region.z / max(aurea.region.w, 1.0), min(uv.y, 1.0 - uv.y));
        float edgeW = exp(-edgeDist * mix(0.8, 4.2, edgeBias / 100.0));
        field = smoothstep(0.36, 0.94, blobs) * mix(0.45, 1.0, edgeW);
        hueMix = blobs;
    }
    if (streakAmt > 0.01 && style != 2) {
        vec2 rp = fx_rot(px, streakAngle);
        float streak = smoothstep(0.55, 0.95, fx_noise(vec2(rp.x / 220.0, rp.y / 26.0 + t * 0.4)));
        field = max(field, streak * (streakAmt / 100.0) * 0.85);
    }
    float bal = colorBalance / 100.0;
    vec3 colA = mix(colorA.rgb, colorC.rgb, clamp(hueMix * 1.4 - 0.2, 0.0, 1.0));
    vec3 colB = mix(colorB.rgb, colorC.rgb, clamp(hueMix * 1.2, 0.0, 1.0));
    vec3 leakCol = mix(colA, colB, clamp(bal + (hueMix - 0.5) * 0.7, 0.0, 1.0));
    return leakCol * field;
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    vec3 base = src.rgb;
    if (diffusion > 0.01) base = mix(base, fx_straight(cx_blur(uv, 9.0)).rgb, diffusion / 100.0 * 0.6);
    base = mix(base, src.rgb, detailKeep / 100.0 * 0.4);
    float flick = 1.0 + (fx_noise(vec2(t * flickerSpeed, seed)) - 0.5) * (flickerAmt / 100.0) * 1.25;
    vec3 leak = cx_leak_field(uv, t) * (leakAmount / 100.0) * flick * 1.35;
    if (halationAmt > 0.01) {
        vec3 hi = fx_straight(cx_blur(uv, 26.0)).rgb;
        leak += colorA.rgb * smoothstep(0.52, 1.0, fx_luma(hi)) * (halationAmt / 100.0) * 0.55;
    }
    vec3 col = fx_blend(base * (sourceOpacity / 100.0), clamp(base + leak, 0.0, 3.5), blendMode);
    col = mix(base, col, blendAmt / 100.0);
    col = cx_sat(col, 1.0 + saturation / 100.0);
    col = (col - 0.18) * (1.0 + contrast / 100.0) + 0.18 + brightness / 100.0 * 0.2;
    col.r *= 1.0 + warmth / 100.0 * 0.16; col.b *= 1.0 - warmth / 100.0 * 0.16;
    col += cx_grain(uv, grainSize, floor(t * 24.0)) * (grainAmount / 100.0) * 0.17;
    vec2 vd = uv - 0.5;
    col *= 1.0 - smoothstep(0.32, 0.92, length(vd)) * (vignetteAmt / 100.0);
    float alpha = max(src.a, clamp(fx_luma(leak) * 1.4, 0.0, 1.0));
    if (leakOnly > 0.5) { col = leak; alpha = clamp(fx_luma(leak) * 1.6, 0.0, 1.0); }
    return vec4(max(col, vec3(0.0)), alpha);
}""",
 [("Warm Edge Leak",{"leakAmount":95,"colorA":"#ff7a2a","colorB":"#ff3a5a","warmth":45,"flickerAmt":38}),
  ("Corner Wash",{"leakStyle":1,"leakCenter":[0.92,0.12],"leakAmount":110,"softness":72}),
  ("Streak Leaks",{"leakStyle":2,"streakAmt":70,"leakAmount":90,"streakAngle":18}),
  ("Full Frame Dream",{"leakStyle":3,"leakAmount":80,"diffusion":45,"grainAmount":35}),
  ("Bokeh Orbs",{"leakStyle":4,"orbCount":11,"orbSize":120,"leakAmount":95}),
  ("Cool Blue Leak",{"colorA":"#2a7aff","colorB":"#7a3aff","colorC":"#a8e8ff","warmth":-50}),
  ("Sunset Leak",{"colorA":"#ff5a2a","colorB":"#ff2a7a","colorC":"#ffc84a","leakAmount":115,"warmth":60}),
  ("Subtle Film",{"leakAmount":36,"flickerAmt":12,"grainAmount":28,"edgeBias":80}),
  ("Heavy Burn",{"leakAmount":170,"edgeBias":88,"flickerAmt":55,"brightness":10}),
  ("Pink Dream",{"colorA":"#ff6ab8","colorB":"#b86aff","colorC":"#ffd0e8","leakStyle":3,"diffusion":38}),
  ("Green Chemical",{"colorA":"#3aff7a","colorB":"#2ad8c8","colorC":"#e8ffb0","warmth":-20}),
  ("Leak Only",{"leakOnly":True,"leakAmount":130}),
  ("Drifting Leaks",{"driftAmt":90,"driftSpeed":1.6,"leakAmount":100,"flickerAmt":40})],
 margin=256)

effect("light-wrap", "BCC Light Wrap", "BCC Lights",
 "Compositing light wrap: background light bleeds over foreground matte edges so the subject sits into the plate.",
 [L("backgroundLayer","Background Layer"), F("wrapAmount","Wrap Amount (%)",62,0,200),
  F("wrapWidth","Wrap Width (px)",26,1,160), F("wrapSoftness","Wrap Softness (%)",48,0,100),
  F("threshold","Alpha Threshold (%)",45,0,100), C("wrapColor","Wrap Color","#ffffff"),
  F("colorizeAmt","Colorize Amount (%)",14,0,100), F("backgroundBlur","Background Blur (px)",18,0,120),
  F("backgroundBrightness","Background Brightness (%)",12,-60,150),
  F("backgroundSaturation","Background Saturation (%)",10,-100,120),
  F("innerWrap","Inner Wrap (%)",35,0,100), F("outerGlow","Outer Glow (%)",22,0,150),
  F("outerWidth","Outer Width (px)",48,2,260), A("lightAngle","Light Angle (deg)",-35),
  F("directionalAmt","Directional Amount (%)",38,0,100), F("edgeContract","Edge Contract (px)",0,-20,20),
  F("edgeFeather","Edge Feather (px)",2,0,30), F("highlightBoost","Highlight Boost (%)",24,0,200),
  F("highlightThresh","Highlight Threshold (%)",58,0,100), F("shadowProtect","Shadow Protection (%)",30,0,100),
  F("detailKeep","Detail Keep (%)",55,0,100), F("diffusion","Diffusion (%)",8,0,100),
  E("blendMode","Blend Mode",BLEND,3), F("blendAmt","Blend Amount (%)",100,0,100),
  B("wrapOnly","Wrap Only View",False), F("saturation","Saturation (%)",4,-100,100),
  F("warmth","Warmth (%)",6,-100,100), F("flickerAmt","Flicker Amount (%)",0,0,100),
  F("flickerSpeed","Flicker Speed (Hz)",5,1,30), F("chromaEdge","Chromatic Edge (px)",0,0,36),
  F("matteChoke","Matte Choke (px)",0,-16,16), F("spillAmt","Spill Amount (%)",18,0,100)],
 r"""
vec4 cx_bg(vec2 uv) {
    if (backgroundLayer_connected) return fx_straight(textureLod(backgroundLayer, cx_edge_uv(uv), 0.0));
    return fx_straight(cx_blur(uv, max(backgroundBlur, 1.0)));
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    float matte = src.a;
    if (matteChoke != 0.0 || edgeContract != 0.0) {
        float mBlur = fx_straight(cx_blur(uv, abs(matteChoke + edgeContract) + 1.0)).a;
        matte = mix(matte, mBlur, clamp(abs(matteChoke + edgeContract) / 18.0, 0.0, 1.0));
        if (matteChoke + edgeContract > 0.0) matte = smoothstep(0.35, 0.85, matte);
    }
    if (edgeFeather > 0.1) matte = mix(matte, fx_straight(cx_blur(uv, edgeFeather)).a, 0.55);
    float th = threshold / 100.0;
    float soft = wrapSoftness / 100.0 * 0.45 + 0.02;
    float inside = smoothstep(th - soft, th + soft, matte);
    float matteBlur = fx_straight(cx_blur(uv, wrapWidth)).a;
    float innerBand = clamp(inside - matteBlur, 0.0, 1.0) * inside;
    float outerBand = clamp(fx_straight(cx_blur(uv, outerWidth)).a - inside, 0.0, 1.0);
    vec2 ldir = fx_dir(lightAngle);
    vec2 grad = cx_grad(uv, 3.0);
    float dirW = 1.0 + (directionalAmt / 100.0) * clamp(dot(normalize(grad + vec2(0.0001)), ldir), -1.0, 1.0) * 0.8;
    vec4 bg = backgroundBlur > 0.5 && backgroundLayer_connected
        ? fx_straight(cx_blur(uv, backgroundBlur * 0.4)) : cx_bg(uv);
    if (backgroundLayer_connected && backgroundBlur > 0.5) {
        vec3 acc = vec3(0.0); float wsum = 0.0;
        int taps = cx_taps();
        for (int i = 0; i < 64; ++i) {
            if (i >= taps) break;
            float tt = (float(i) + 0.5) / float(taps);
            float a = float(i) * 2.39996323;
            vec2 off = fx_uv(vec2(cos(a), sin(a)) * backgroundBlur * sqrt(tt));
            float w = exp(-2.2 * tt);
            acc += cx_bg(uv + off).rgb * w; wsum += w;
        }
        bg.rgb = acc / max(wsum, 1e-5);
    }
    vec3 bgCol = cx_sat(bg.rgb, 1.0 + backgroundSaturation / 100.0) * (1.0 + backgroundBrightness / 100.0);
    vec3 wrapCol = mix(bgCol, wrapColor.rgb * (0.35 + fx_luma(bgCol)), colorizeAmt / 100.0);
    float flick = 1.0 + (fx_noise(vec2(t * flickerSpeed, seed)) - 0.5) * (flickerAmt / 100.0);
    float wrapMask = innerBand * (innerWrap / 100.0 + 0.55) * dirW;
    wrapMask *= 1.0 - (shadowProtect / 100.0) * (1.0 - smoothstep(0.05, 0.5, fx_luma(src.rgb)));
    vec3 base = src.rgb;
    if (diffusion > 0.01) base = mix(base, fx_straight(cx_blur(uv, 7.0)).rgb, diffusion / 100.0 * 0.55);
    base = mix(base, src.rgb, detailKeep / 100.0 * 0.4);
    vec3 col = mix(base, wrapCol, clamp(wrapMask * (wrapAmount / 100.0), 0.0, 1.0));
    col += wrapCol * outerBand * (outerGlow / 100.0) * flick;
    col += wrapCol * innerBand * (spillAmt / 100.0) * 0.5;
    if (highlightBoost > 0.01) {
        vec3 hi = fx_bright(vec4(bgCol, 1.0), highlightThresh / 100.0, 0.3).rgb;
        col += hi * innerBand * (highlightBoost / 100.0) * 0.8;
    }
    if (chromaEdge > 0.01) {
        vec2 coff = fx_uv(ldir * chromaEdge);
        col.r += fx_straight(cx_blur(uv + coff, wrapWidth)).a * innerBand * 0.22;
        col.b += fx_straight(cx_blur(uv - coff, wrapWidth)).a * innerBand * 0.22;
    }
    col = fx_blend(base, clamp(col, 0.0, 3.0), blendMode);
    col = mix(base, col, blendAmt / 100.0);
    col = cx_sat(col, 1.0 + saturation / 100.0);
    col.r *= 1.0 + warmth / 100.0 * 0.14; col.b *= 1.0 - warmth / 100.0 * 0.14;
    float alpha = max(matte, clamp(outerBand * outerGlow / 120.0, 0.0, 1.0));
    if (wrapOnly > 0.5) { col = wrapCol * clamp(wrapMask + outerBand, 0.0, 1.0); alpha = clamp(wrapMask + outerBand, 0.0, 1.0); }
    return vec4(max(col, vec3(0.0)), alpha);
}""",
 [("Soft Comp Wrap",{"wrapAmount":80,"wrapWidth":34,"backgroundBlur":30,"innerWrap":55}),
  ("Strong Backlight",{"wrapAmount":140,"outerGlow":85,"highlightBoost":80,"directionalAmt":75}),
  ("Tight Edge",{"wrapWidth":10,"wrapAmount":70,"edgeFeather":1,"detailKeep":80}),
  ("Wide Bloom Wrap",{"wrapWidth":70,"outerWidth":130,"outerGlow":70,"wrapSoftness":80}),
  ("Warm Sunset Wrap",{"wrapColor":"#ffb060","colorizeAmt":55,"warmth":45,"wrapAmount":105}),
  ("Cool Studio",{"wrapColor":"#a8d0ff","colorizeAmt":45,"warmth":-35,"wrapAmount":85}),
  ("Directional Left",{"lightAngle":-90,"directionalAmt":95,"wrapAmount":110}),
  ("Directional Top",{"lightAngle":0,"directionalAmt":90,"wrapAmount":100}),
  ("Choked Matte",{"matteChoke":7,"edgeContract":5,"wrapAmount":90,"wrapWidth":22}),
  ("Spill Heavy",{"spillAmt":85,"wrapAmount":95,"backgroundSaturation":55}),
  ("Wrap Only",{"wrapOnly":True,"wrapAmount":130,"outerGlow":70}),
  ("Subtle Integrate",{"wrapAmount":34,"wrapWidth":18,"outerGlow":8,"highlightBoost":10}),
  ("Flicker Practical",{"flickerAmt":55,"wrapAmount":110,"outerGlow":65,"warmth":35})],
 margin=320)

effect("lightning", "BCC Lightning", "BCC Lights",
 "Procedural lightning bolt between two points with fractal branching, core/glow layers, impact flash and animated strike timing.",
 [P("startPoint","Start Point",[0.32,0.06]), P("endPoint","End Point",[0.58,0.94]),
  F("boltWidth","Bolt Width (px)",4.5,0.5,36), C("boltColor","Bolt Color","#bcd8ff"),
  C("coreColor","Core Color","#ffffff"), F("coreAmt","Core Amount (%)",90,0,160),
  F("glowWidth","Glow Width (px)",38,2,260), F("glowAmt","Glow Amount (%)",80,0,260),
  F("intensity","Intensity (%)",125,0,350), F("jaggedness","Jaggedness (%)",62,0,100),
  F("detailScale","Detail Scale (px)",90,16,420), I("branchCount","Branch Count",5,0,12),
  F("branchLength","Branch Length (%)",42,0,100), F("branchWidth","Branch Width (%)",45,0,100),
  F("strikeRate","Strike Rate (Hz)",1.6,0.1,12), F("strikeDuty","Strike Duty (%)",42,4,100),
  F("flickerAmt","Flicker Amount (%)",45,0,100), F("impactAmt","Impact Flash (%)",70,0,260),
  F("impactSize","Impact Size (px)",70,4,360), F("sourceAmt","Source Glow (%)",40,0,200),
  F("atmosphere","Atmosphere Scatter (%)",36,0,100), F("sparkAmt","Spark Amount (%)",30,0,100),
  F("sparkSize","Spark Size (px)",2.6,0.5,10), F("taperStart","Taper Start (%)",18,0,100),
  F("taperEnd","Taper End (%)",38,0,100), F("secondBoltAmt","Second Bolt Amount (%)",0,0,100),
  P("secondEnd","Second Bolt End",[0.8,0.9]), C("secondColor","Second Bolt Color","#d8b8ff"),
  E("blendMode","Blend Mode",BLEND,1), F("blendAmt","Blend Amount (%)",100,0,100),
  F("sourceOpacity","Source Opacity (%)",100,0,100), B("boltOnly","Bolt Only View",False),
  F("ambientFlash","Ambient Flash (%)",22,0,120), F("smokeAmt","Smoke Amount (%)",12,0,100)],
 r"""
float cx_bolt_dist(vec2 px, vec2 a, vec2 b, float seedOff, float t, out float along) {
    vec2 ba = b - a;
    along = clamp(dot(px - a, ba) / max(dot(ba, ba), 1e-5), 0.0, 1.0);
    vec2 base = a + ba * along;
    vec2 perp = normalize(vec2(-ba.y, ba.x) + vec2(0.001));
    float disp = 0.0;
    float amp = (jaggedness / 100.0) * detailScale * 0.85;
    float freq = 3.0;
    for (int i = 0; i < 5; ++i) {
        float fi = float(i);
        disp += (fx_noise(vec2(along * freq + seedOff * 7.0 + floor(t * strikeRate) * 13.7, seedOff + fi * 3.1)) - 0.5) * 2.0 * amp;
        amp *= 0.48; freq *= 2.15;
    }
    disp *= sin(along * 3.14159265);
    vec2 displaced = base + perp * disp;
    return length(px - displaced);
}
vec3 cx_bolt(vec2 uv, vec2 a, vec2 b, vec3 color, float seedOff, float t) {
    vec2 px = fx_px(uv); vec2 apx = fx_px(a); vec2 bpx = fx_px(b);
    float along;
    float dist = cx_bolt_dist(px, apx, bpx, seedOff, t, along);
    float taper = mix(1.0 - taperStart / 140.0, 1.0 - taperEnd / 140.0, along);
    float w = max(boltWidth * taper, 0.3);
    float core = exp(-pow(dist / w, 2.0) * 2.6);
    float glow = exp(-pow(dist / max(glowWidth * taper, 1.0), 2.0) * 1.9);
    float scatter = exp(-dist / max(glowWidth * 3.4, 1.0)) * (atmosphere / 100.0);
    vec3 col = color * (glow * (glowAmt / 100.0) + scatter * 0.5);
    col += mix(color, coreColor.rgb, coreAmt / 100.0) * core * 2.1;
    int branches = int(floor(branchCount + 0.5));
    for (int i = 0; i < 12; ++i) {
        if (i >= branches) break;
        float fi = float(i);
        float bt = 0.14 + fx_hash(vec2(fi * 3.9 + seedOff, floor(t * strikeRate))) * 0.72;
        vec2 bStart = mix(apx, bpx, bt);
        float bAlong;
        float mainDisp = cx_bolt_dist(bStart, apx, bpx, seedOff, t, bAlong);
        vec2 dir = normalize(bpx - apx + vec2(0.001));
        vec2 perp = vec2(-dir.y, dir.x);
        float side = fx_hash(vec2(fi * 7.3 + seedOff, floor(t * strikeRate))) > 0.5 ? 1.0 : -1.0;
        vec2 bEnd = bStart + (dir * 0.75 + perp * side * 0.85) * length(bpx - apx) * (branchLength / 100.0) * (0.45 + fx_hash(vec2(fi, seedOff)) * 0.7);
        float bAlong2;
        float bDist = cx_bolt_dist(px, bStart, bEnd, seedOff + fi * 5.7, t, bAlong2);
        float bw = max(boltWidth * (branchWidth / 100.0) * (1.0 - bAlong2 * 0.7), 0.25);
        col += color * exp(-pow(bDist / max(glowWidth * 0.55, 1.0), 2.0) * 2.0) * (glowAmt / 100.0) * 0.55;
        col += mix(color, coreColor.rgb, coreAmt / 100.0) * exp(-pow(bDist / bw, 2.0) * 2.6) * 1.25;
    }
    float impact = exp(-pow(length(px - bpx) / max(impactSize, 1.0), 2.0) * 2.0);
    col += mix(color, coreColor.rgb, 0.7) * impact * (impactAmt / 100.0) * 1.5;
    float source = exp(-pow(length(px - apx) / max(impactSize * 0.65, 1.0), 2.0) * 2.0);
    col += color * source * (sourceAmt / 100.0);
    return col * (intensity / 100.0);
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    float strikePhase = fract(t * strikeRate);
    float strike = strikePhase < strikeDuty / 100.0 ? 1.0 : 0.06;
    float flick = 1.0 + (fx_noise(vec2(t * 31.0, seed)) - 0.5) * (flickerAmt / 100.0) * 1.5;
    vec3 bolt = cx_bolt(uv, startPoint, endPoint, boltColor.rgb, seed, t) * strike * flick;
    if (secondBoltAmt > 0.01) bolt += cx_bolt(uv, startPoint, secondEnd, secondColor.rgb, seed + 21.0, t + 0.37) * (secondBoltAmt / 100.0) * strike * flick;
    if (sparkAmt > 0.01) {
        vec2 rel = fx_px(uv) - fx_px(endPoint);
        vec2 cell = floor((rel + vec2(0.0, t * 170.0)) / max(sparkSize * 3.0, 1.0));
        float spark = step(1.0 - sparkAmt / 100.0 * 0.09, fx_hash(cell + seed));
        bolt += vec3(0.85, 0.9, 1.0) * spark * exp(-length(rel) / max(impactSize * 2.6, 1.0)) * 2.2 * strike;
    }
    if (smokeAmt > 0.01) {
        float smoke = fx_fbm(fx_px(uv) / 150.0 + vec2(0.0, t * 0.25), 4);
        bolt += boltColor.rgb * smoothstep(0.45, 0.85, smoke) * clamp(fx_luma(bolt), 0.0, 1.0) * (smokeAmt / 100.0) * 0.7;
    }
    vec3 col = src.rgb * (sourceOpacity / 100.0);
    col *= 1.0 + (ambientFlash / 100.0) * strike * flick * 0.55;
    col = fx_blend(col, clamp(col + bolt, 0.0, 3.5), blendMode);
    col = mix(src.rgb, col, blendAmt / 100.0);
    float alpha = max(src.a, clamp(fx_luma(bolt) * 1.6, 0.0, 1.0));
    if (boltOnly > 0.5) { col = bolt; alpha = clamp(fx_luma(bolt) * 1.7, 0.0, 1.0); }
    return vec4(max(col, vec3(0.0)), alpha);
}""",
 [("Storm Strike",{"intensity":155,"branchCount":8,"strikeRate":2.2,"ambientFlash":45}),
  ("Constant Arc",{"strikeDuty":100,"flickerAmt":65,"intensity":135,"jaggedness":48}),
  ("Purple Tempest",{"boltColor":"#c89aff","secondBoltAmt":75,"secondColor":"#7ad8ff","branchCount":9}),
  ("Thin Crackle",{"boltWidth":2.2,"glowWidth":18,"jaggedness":85,"detailScale":60,"branchCount":10}),
  ("Thick Bolt",{"boltWidth":9,"glowWidth":80,"intensity":175,"impactSize":120}),
  ("Rare Strike",{"strikeRate":0.55,"strikeDuty":16,"intensity":190,"ambientFlash":70}),
  ("Rapid Strobe",{"strikeRate":6.5,"strikeDuty":38,"flickerAmt":75}),
  ("Diagonal Bolt",{"startPoint":[0.08,0.1],"endPoint":[0.9,0.88],"branchCount":7}),
  ("Ground Impact",{"impactAmt":160,"impactSize":130,"sparkAmt":85,"intensity":150}),
  ("Bolt Only",{"boltOnly":True,"intensity":175,"branchCount":8}),
  ("Blue Electric",{"boltColor":"#5ab8ff","glowAmt":110,"atmosphere":65}),
  ("Golden Lightning",{"boltColor":"#ffd76a","intensity":145,"ambientFlash":38}),
  ("Smoky Storm",{"smokeAmt":75,"atmosphere":80,"glowWidth":75,"intensity":140})],
 margin=384)

effect("linear-wipe", "BCC Linear Wipe", "BCC Transitions",
 "Directional wipe with feathered edge, edge glow, chromatic fringe and optional noise breakup along the wipe front.",
 [F("percentDone","Percent Done (%)",50,0,100), L("revealLayer","Layer to Reveal"),
  A("wipeAngle","Wipe Angle (deg)",90), F("feather","Feather (px)",42,0,320),
  F("edgeGlowAmt","Edge Glow Amount (%)",38,0,220), F("edgeGlowWidth","Edge Glow Width (px)",20,1,160),
  C("edgeColor","Edge Color","#ffd9a8"), F("chromaAmt","Chromatic Fringe (px)",5,0,50),
  F("noiseBreakup","Noise Breakup (%)",22,0,100), F("noiseScale","Noise Scale (px)",90,10,500),
  F("blurEdge","Edge Blur (px)",10,0,120), F("brightnessEdge","Edge Brightness (%)",18,0,150),
  B("animateAuto","Auto Animate (clip length)",False), F("autoDuration","Auto Duration (s)",1.8,0.2,10),
  E("easing","Easing",["Linear","Smooth","Ease In","Ease Out","Ease In Out"],1),
  F("holdIn","Hold In (%)",0,0,50), F("holdOut","Hold Out (%)",0,0,50),
  B("reverse","Reverse Direction",False), F("saturationEdge","Edge Saturation (%)",16,-100,120),
  F("shadowAmt","Edge Shadow (%)",18,0,100), F("shadowOffset","Shadow Offset (px)",14,0,100),
  F("grainAmt","Grain Amount (%)",8,0,100), F("vignetteAmt","Vignette Amount (%)",10,0,100),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100),
  F("softnessCurve","Softness Curve (%)",50,0,100), F("edgeLineAmt","Edge Line Amount (%)",14,0,100),
  F("edgeLineWidth","Edge Line Width (px)",3,0.5,30), C("edgeLineColor","Edge Line Color","#ffffff"),
  F("distortEdge","Edge Distortion (px)",6,0,80), F("distortSpeed","Distortion Speed (x)",0.7,0,5),
  F("midpoint","Midpoint (%)",50,10,90)],
 r"""
vec4 cx_reveal(vec2 uv) {
    if (revealLayer_connected) return fx_straight(textureLod(revealLayer, cx_edge_uv(uv), 0.0));
    vec4 s = cx_straight(uv);
    return vec4(cx_sat(s.rgb, 1.3) * vec3(1.05, 1.0, 0.92), s.a);
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    float p = percentDone / 100.0;
    if (animateAuto > 0.5) p = clamp(aurea.time.x / max(autoDuration, 0.05), 0.0, 1.0);
    if (reverse > 0.5) p = 1.0 - p;
    p = clamp((p - holdIn / 100.0) / max(1.0 - (holdIn + holdOut) / 100.0, 0.05), 0.0, 1.0);
    int ez = int(floor(easing + 0.5));
    if (ez == 1) p = p * p * (3.0 - 2.0 * p);
    else if (ez == 2) p = p * p;
    else if (ez == 3) p = 1.0 - (1.0 - p) * (1.0 - p);
    else if (ez == 4) p = p < 0.5 ? 2.0 * p * p : 1.0 - pow(-2.0 * p + 2.0, 2.0) * 0.5;
    vec2 dir = fx_dir(wipeAngle);
    vec2 px = fx_px(uv);
    float proj = dot(uv - 0.5, dir) + 0.5;
    float noise = (fx_fbm(px / max(noiseScale, 5.0) + seed * 3.3, 4) - 0.5) * (noiseBreakup / 100.0) * 0.42;
    float distort = sin(dot(px, vec2(-dir.y, dir.x)) * 0.035 + t * distortSpeed * 3.0) * distortEdge / max(aurea.region.w, 1.0);
    float field = proj + noise + distort;
    float thresh = mix(-0.22, 1.22, p) + (midpoint / 100.0 - 0.5) * 0.2;
    float featherUv = max(feather, 0.5) / max(aurea.region.w, 1.0);
    float curve = mix(0.6, 2.2, softnessCurve / 100.0);
    float mixT = smoothstep(thresh + featherUv, thresh - featherUv, field);
    mixT = pow(clamp(mixT, 0.0, 1.0), curve) / max(pow(clamp(mixT, 0.0, 1.0), curve) + pow(1.0 - clamp(mixT, 0.0, 1.0), curve), 0.001);
    float edgeBand = smoothstep(featherUv * 1.6 + edgeGlowWidth / max(aurea.region.w, 1.0), 0.0, abs(field - thresh));
    vec4 src = blurEdge > 0.5 ? fx_straight(cx_blur(uv, blurEdge * edgeBand)) : cx_straight(uv);
    vec4 rev = cx_reveal(uv);
    vec3 col = mix(src.rgb, rev.rgb, mixT);
    float alpha = mix(src.a, rev.a, mixT);
    if (chromaAmt > 0.01) {
        vec2 coff = fx_uv(dir * chromaAmt * edgeBand);
        col.r = mix(col.r, cx_straight(uv + coff).r, 0.7 * edgeBand + 0.15);
        col.b = mix(col.b, cx_reveal(uv - coff).b, 0.7 * edgeBand + 0.15);
    }
    col = cx_sat(col, 1.0 + (saturationEdge / 100.0) * edgeBand);
    col *= 1.0 + (brightnessEdge / 100.0) * edgeBand;
    col += edgeColor.rgb * edgeBand * (edgeGlowAmt / 100.0) * 0.85;
    float lineBand = smoothstep(edgeLineWidth / max(aurea.region.w, 1.0) * 1.8, 0.0, abs(field - thresh));
    col = mix(col, edgeLineColor.rgb, lineBand * (edgeLineAmt / 100.0));
    if (shadowAmt > 0.01) {
        float shadowBand = smoothstep(featherUv * 2.4, featherUv * 0.6, field - thresh + shadowOffset / max(aurea.region.w, 1.0));
        col *= 1.0 - shadowBand * (1.0 - mixT) * (shadowAmt / 100.0) * 0.65;
    }
    col += cx_grain(uv, 1.5, floor(t * 24.0)) * (grainAmt / 100.0) * 0.16;
    vec2 vd = uv - 0.5;
    col *= 1.0 - smoothstep(0.32, 0.92, length(vd)) * (vignetteAmt / 100.0);
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, alpha, blendAmt / 100.0));
}""",
 [("Soft Glow Wipe",{"percentDone":50,"feather":90,"edgeGlowAmt":85,"edgeGlowWidth":42}),
  ("Hard Edge",{"percentDone":50,"feather":3,"edgeGlowAmt":8,"edgeLineAmt":55,"noiseBreakup":0}),
  ("Vertical Wipe",{"percentDone":50,"wipeAngle":0,"feather":60}),
  ("Diagonal Wipe",{"percentDone":50,"wipeAngle":45,"feather":70,"edgeGlowAmt":60}),
  ("Noise Breakup",{"percentDone":50,"noiseBreakup":85,"noiseScale":130,"feather":55}),
  ("Chromatic Edge",{"percentDone":50,"chromaAmt":26,"edgeGlowAmt":70,"saturationEdge":55}),
  ("Shadow Wipe",{"percentDone":50,"shadowAmt":75,"shadowOffset":30,"feather":36}),
  ("Neon Line",{"percentDone":50,"edgeLineAmt":95,"edgeLineColor":"#2ad8ff","edgeColor":"#2a9aff","edgeGlowAmt":95}),
  ("Auto Wipe",{"animateAuto":True,"autoDuration":2.2,"percentDone":50,"feather":75}),
  ("Reverse Wipe",{"percentDone":50,"reverse":True,"feather":65}),
  ("Distorted Front",{"percentDone":50,"distortEdge":42,"noiseBreakup":45,"feather":60}),
  ("Blur Edge",{"percentDone":50,"blurEdge":55,"feather":110,"edgeGlowAmt":35}),
  ("Golden Edge",{"percentDone":50,"edgeColor":"#ffb040","edgeLineColor":"#ffe2a8","edgeGlowAmt":105,"brightnessEdge":45})],
 margin=192)

effect("pencil-sketch", "BCC Pencil Sketch", "BCC Art Looks",
 "Hand-drawn pencil sketch: fine thresholded lines, cross-hatching in shadows, graphite grain on warm paper.",
 [F("soften","Soften (px)",8,0,44), E("lineStyle","Line Style",["Light","Medium","Heavy"],0),
  F("lineThreshold","Line Threshold (%)",26,0,100), F("lineWidth","Line Width (px)",1.7,0.4,8),
  F("boostContrast","Boost Contrast (%)",24,0,100), F("sensitivity","Sensitivity (%)",62,0,100),
  F("thicken","Thicken (px)",0.6,0,6), F("lineBlur","Line Blur (px)",1.1,0,8),
  F("medianAmt","Median Amount (%)",32,0,100), F("fgOpacity","FG Opacity (%)",92,0,100),
  C("fgColor","FG Color","#2a2622"), F("bgOpacity","BG Opacity (%)",100,0,100),
  C("bgColor","BG Color","#f6f1e4"), B("reverseColors","Reverse Colors",False),
  F("shadingAmt","Shading Amount (%)",58,0,100), F("hatchAmt","Hatching Amount (%)",38,0,100),
  F("hatchSpacing","Hatch Spacing (px)",8,3,36), A("hatchAngle","Hatch Angle (deg)",38),
  F("crossHatchAmt","Cross-Hatch Amount (%)",30,0,100), A("crossHatchAngle","Cross-Hatch Angle (deg)",-52),
  F("graphiteGrain","Graphite Grain (%)",42,0,100), F("grainScale","Grain Scale (px)",1.8,0.5,8),
  F("paperTexture","Paper Texture (%)",30,0,100), F("paperScale","Paper Scale (px)",3.6,1,24),
  F("smudgeAmt","Smudge Amount (%)",18,0,100), A("smudgeAngle","Smudge Angle (deg)",-14),
  F("edgeDarken","Edge Darkening (%)",12,0,100), E("applyMode","Apply Mode",BLEND,0),
  F("applyMix","Apply Mix (%)",100,0,100), B("keepColor","Keep Some Color",False),
  F("colorAmt","Color Amount (%)",22,0,100), E("viewMode","View",["Result","Lines Only","Shading Only"],0),
  F("detailKeep","Detail Keep (%)",30,0,100), F("boilAmt","Line Boil Amount (px)",0,0,5)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec2 boil = boilAmt > 0.01 ? fx_uv((fx_hash2(vec2(floor(t * 8.0), seed)) - 0.5) * boilAmt * 2.0) : vec2(0.0);
    vec2 suv = uv + boil;
    vec4 src = cx_straight(suv);
    vec4 smoothC = fx_straight(cx_smooth(suv, soften, 0.42));
    smoothC.rgb = mix(smoothC.rgb, src.rgb, detailKeep / 100.0 * 0.45);
    float luma = fx_luma(smoothC.rgb);
    luma = clamp((luma - 0.18) * (1.0 + boostContrast / 100.0) + 0.18, 0.0, 1.0);
    float shade = pow(clamp(luma, 0.0, 1.0), mix(1.8, 0.7, sensitivity / 100.0));
    shade = mix(1.0, shade, shadingAmt / 100.0);
    if (smudgeAmt > 0.01) {
        vec2 dir = fx_dir(smudgeAngle);
        float acc = 0.0; float wsum = 0.0;
        for (int i = 0; i < 10; ++i) {
            float s = (float(i) / 9.0 - 0.5) * smudgeAmt * 0.32;
            float l = fx_luma(fx_straight(cx_blur(suv + fx_uv(dir * s), soften * 0.55)).rgb);
            float w = exp(-abs(s) * 0.09);
            acc += l * w; wsum += w;
        }
        shade = mix(shade, pow(clamp(acc / max(wsum, 1e-5), 0.0, 1.0), mix(1.8, 0.7, sensitivity / 100.0)), smudgeAmt / 100.0 * 0.65);
    }
    vec2 hp = fx_rot(fx_px(uv), hatchAngle);
    float hatchLine = smoothstep(0.4, 0.5, abs(fract(hp.x / max(hatchSpacing, 1.0)) - 0.5));
    float hatch = hatchLine * smoothstep(0.62, 0.2, shade) * (hatchAmt / 100.0);
    vec2 cp = fx_rot(fx_px(uv), crossHatchAngle);
    float crossLine = smoothstep(0.4, 0.5, abs(fract(cp.x / max(hatchSpacing * 0.85, 1.0)) - 0.5));
    float cross = crossLine * smoothstep(0.38, 0.08, shade) * (crossHatchAmt / 100.0);
    shade *= 1.0 - clamp(hatch + cross, 0.0, 1.0) * 0.6;
    float styleW = lineStyle < 0.5 ? 0.62 : (lineStyle < 1.5 ? 1.0 : 1.65);
    float e = cx_edge(suv, lineWidth * styleW);
    float e2 = cx_edge(suv + fx_uv(vec2(thicken, 0.0)), lineWidth * styleW);
    float e3 = cx_edge(suv - fx_uv(vec2(0.0, thicken)), lineWidth * styleW);
    float edge = max(e, max(e2, e3) * 0.85);
    if (lineBlur > 0.1) edge = mix(edge, cx_edge(suv, lineWidth * styleW + lineBlur), 0.5);
    if (medianAmt > 0.01) edge = mix(edge, min(edge, cx_edge(suv + fx_uv(vec2(2.0, 2.0)), lineWidth * styleW) * 1.25), medianAmt / 100.0);
    float th = lineThreshold / 100.0 * 0.48;
    float line = smoothstep(th, th + 0.2, edge);
    float grain = fx_noise(fx_px(uv) / max(grainScale, 0.5) + seed * 2.9);
    float paper = fx_fbm(fx_px(uv) / max(paperScale, 0.5), 3);
    float tone = shade * (1.0 - line * 0.9);
    tone *= 1.0 - (grain - 0.5) * (graphiteGrain / 100.0) * 0.48 * (1.0 - tone);
    tone *= 1.0 + (paper - 0.5) * (paperTexture / 100.0) * 0.28;
    vec2 vd = uv - 0.5;
    tone *= 1.0 - smoothstep(0.36, 0.88, length(vd)) * (edgeDarken / 100.0) * 0.55;
    vec3 fg = fgColor.rgb; vec3 bg = bgColor.rgb;
    if (reverseColors > 0.5) { vec3 tmp = fg; fg = bg; bg = tmp; }
    vec3 col = mix(fg, bg, clamp(tone, 0.0, 1.0));
    float alpha = mix(fgOpacity / 100.0, bgOpacity / 100.0, clamp(tone, 0.0, 1.0)) * src.a;
    if (keepColor > 0.5) col = mix(col, src.rgb * (0.4 + tone), colorAmt / 100.0);
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) col = mix(bg, fg, line);
    else if (vm == 2) col = mix(fg, bg, clamp(shade, 0.0, 1.0));
    vec3 blended = fx_blend(src.rgb, max(col, vec3(0.0)), applyMode);
    return vec4(mix(src.rgb, blended, applyMix / 100.0), mix(src.a, alpha, applyMix / 100.0));
}""",
 [("Classic Pencil",{"lineStyle":0,"shadingAmt":62,"hatchAmt":45,"graphiteGrain":50}),
  ("Architectural",{"lineThreshold":36,"shadingAmt":34,"hatchAmt":18,"medianAmt":65,"paperTexture":18}),
  ("Heavy Graphite",{"lineStyle":2,"lineWidth":3,"shadingAmt":82,"crossHatchAmt":65,"graphiteGrain":70}),
  ("Light Sketch",{"lineThreshold":42,"shadingAmt":38,"sensitivity":82,"hatchAmt":22}),
  ("Cross Hatched",{"hatchAmt":85,"crossHatchAmt":80,"hatchSpacing":6.5,"shadingAmt":48}),
  ("Sepia Sketch",{"bgColor":"#ecd8ae","fgColor":"#4a2c14","paperTexture":55}),
  ("White Pencil",{"reverseColors":True,"bgColor":"#14161c","fgColor":"#f2ead8"}),
  ("Color Pencil Wash",{"keepColor":True,"colorAmt":48,"shadingAmt":52}),
  ("Smudged Drawing",{"smudgeAmt":80,"soften":14,"hatchAmt":16,"graphiteGrain":60}),
  ("Boiling Lines",{"boilAmt":2.6,"lineWidth":2.2,"paperTexture":45}),
  ("High Contrast Ink",{"boostContrast":78,"sensitivity":28,"shadingAmt":88,"lineStyle":1}),
  ("Lines Only",{"viewMode":1,"lineWidth":2.4}),
  ("Soft Shading",{"sensitivity":92,"soften":16,"shadingAmt":72,"hatchAmt":24,"lineThreshold":34})],
 margin=96)

effect("pixel-dissolve", "BCC Pixel Dissolve", "BCC Transitions",
 "Blocky pixel dissolve: cells flip to the reveal layer in random, luma or directional order with edge glow and chromatic split.",
 [F("percentDone","Percent Done (%)",50,0,100), L("revealLayer","Layer to Reveal"),
  F("blockSize","Block Size (px)",26,3,160), E("dissolveOrder","Dissolve Order",["Random","Luma","Directional","Radial","Noise"],0),
  A("orderAngle","Order Angle (deg)",90), P("center","Center",[0.5,0.5]),
  F("softness","Cell Softness (%)",24,0,100), F("edgeGlowAmt","Edge Glow Amount (%)",34,0,220),
  C("edgeColor","Edge Color","#7ad8ff"), F("chromaAmt","Chromatic Split (px)",6,0,60),
  F("blockScaleAnim","Block Scale Animation (%)",30,0,100), F("blockRotate","Block Rotation (deg)",0,-90,90),
  F("brightnessPeak","Brightness Peak (%)",18,0,150), F("saturationPeak","Saturation Peak (%)",20,-100,130),
  F("noiseAmt","Digital Noise (%)",16,0,100), F("scanlineAmt","Scanline Amount (%)",12,0,100),
  B("animateAuto","Auto Animate (clip length)",False), F("autoDuration","Auto Duration (s)",1.8,0.2,10),
  E("easing","Easing",["Linear","Smooth","Ease In","Ease Out","Stepped"],1),
  F("midpoint","Midpoint (%)",50,10,90), E("blendMode","Blend Mode",BLEND,0),
  F("blendAmt","Blend Amount (%)",100,0,100), B("reverse","Reverse Direction",False),
  F("seedOffset","Seed Offset",4,0,99), F("grainAmt","Grain Amount (%)",10,0,100),
  F("vignetteAmt","Vignette Amount (%)",10,0,100), F("blockJitter","Block Jitter (px)",8,0,80),
  F("colorShift","Color Shift (%)",18,0,100), F("glowRadius","Glow Radius (px)",30,2,180),
  F("holdIn","Hold In (%)",0,0,50), F("holdOut","Hold Out (%)",0,0,50)],
 r"""
vec4 cx_reveal(vec2 uv) {
    if (revealLayer_connected) return fx_straight(textureLod(revealLayer, cx_edge_uv(uv), 0.0));
    vec4 s = cx_straight(uv);
    return vec4(cx_sat(s.rgb, 1.4) * vec3(0.94, 1.04, 1.1), s.a);
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    float p = percentDone / 100.0;
    if (animateAuto > 0.5) p = clamp(aurea.time.x / max(autoDuration, 0.05), 0.0, 1.0);
    if (reverse > 0.5) p = 1.0 - p;
    p = clamp((p - holdIn / 100.0) / max(1.0 - (holdIn + holdOut) / 100.0, 0.05), 0.0, 1.0);
    int ez = int(floor(easing + 0.5));
    if (ez == 1) p = p * p * (3.0 - 2.0 * p);
    else if (ez == 2) p = p * p;
    else if (ez == 3) p = 1.0 - (1.0 - p) * (1.0 - p);
    else if (ez == 4) p = floor(p * 11.0) / 11.0;
    float mid = midpoint / 100.0;
    float bell = exp(-pow((p - mid) / 0.26, 2.0));
    vec2 px = fx_px(uv);
    vec2 cell = floor(px / max(blockSize, 1.0));
    vec2 cellCenter = (cell + 0.5) * blockSize;
    vec2 cellUv = cellCenter / aurea.region.zw;
    int order = int(floor(dissolveOrder + 0.5));
    float field;
    if (order == 1) field = fx_luma(cx_straight(cellUv).rgb);
    else if (order == 2) field = dot(cellUv - 0.5, fx_dir(orderAngle)) + 0.5;
    else if (order == 3) { vec2 d = cellUv - center; d.x *= aurea.region.z / max(aurea.region.w, 1.0); field = length(d) * 1.35; }
    else if (order == 4) field = fx_fbm(cellCenter / 150.0 + seedOffset, 3);
    else field = fx_hash(cell + vec2(seed + seedOffset, seedOffset * 2.0));
    float thresh = mix(1.18, -0.18, p);
    float soft = softness / 100.0 * 0.34 + 0.005;
    float mixT = smoothstep(thresh + soft, thresh - soft, field);
    float edgeBand = smoothstep(soft * 2.4, 0.0, abs(field - thresh));
    vec2 jitter = (fx_hash2(cell + vec2(floor(t * 9.0) + seedOffset, seed)) - 0.5) * blockJitter * bell;
    vec2 local = (px - cellCenter) / max(blockSize, 1.0);
    float scaleAnim = 1.0 - (blockScaleAnim / 100.0) * edgeBand * 0.55;
    vec2 sampleLocal = fx_rot(local, radians(blockRotate) * edgeBand) / max(scaleAnim, 0.15);
    vec2 suv = (cellCenter + sampleLocal * blockSize + jitter) / aurea.region.zw;
    vec2 flatUv = cellUv + jitter / aurea.region.zw;
    vec2 useUv = mix(suv, flatUv, edgeBand * 0.55);
    vec4 srcC = cx_straight(useUv);
    vec4 revC = cx_reveal(useUv);
    vec3 col = mix(srcC.rgb, revC.rgb, mixT);
    float alpha = mix(srcC.a, revC.a, mixT);
    if (chromaAmt > 0.01) {
        vec2 coff = fx_uv(vec2(chromaAmt * (0.3 + bell), 0.0));
        col.r = mix(col.r, mix(cx_straight(useUv + coff).r, cx_reveal(useUv + coff).r, mixT), 0.72);
        col.b = mix(col.b, mix(cx_straight(useUv - coff).b, cx_reveal(useUv - coff).b, mixT), 0.72);
    }
    col = cx_hue(col, (colorShift / 100.0) * edgeBand * 1.6);
    col = cx_sat(col, 1.0 + (saturationPeak / 100.0) * bell);
    col *= 1.0 + (brightnessPeak / 100.0) * bell;
    col += edgeColor.rgb * edgeBand * (edgeGlowAmt / 100.0) * 0.8;
    if (glowRadius > 1.0) {
        vec3 hi = fx_straight(cx_blur(uv, glowRadius)).rgb;
        col += edgeColor.rgb * fx_luma(hi) * edgeBand * 0.22;
    }
    float digi = step(1.0 - noiseAmt / 100.0 * 0.13 * bell, fx_hash(cell + vec2(floor(t * 12.0), seedOffset)));
    col = mix(col, fx_hash2(cell + floor(t * 12.0)).xyx, digi * 0.8);
    float scan = 0.5 + 0.5 * sin(px.y * 3.14159265);
    col *= 1.0 - (1.0 - scan) * (scanlineAmt / 100.0) * bell * 0.55;
    col += cx_grain(uv, 1.5, floor(t * 24.0)) * (grainAmt / 100.0) * 0.16 * (0.3 + bell);
    vec2 vd = uv - 0.5;
    col *= 1.0 - smoothstep(0.32, 0.92, length(vd)) * (vignetteAmt / 100.0);
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, alpha, blendAmt / 100.0));
}""",
 [("Classic Pixel Dissolve",{"percentDone":50,"blockSize":30,"edgeGlowAmt":45}),
  ("Fine Pixels",{"percentDone":50,"blockSize":9,"softness":38,"chromaAmt":4}),
  ("Huge Blocks",{"percentDone":50,"blockSize":95,"blockJitter":22,"edgeGlowAmt":60}),
  ("Luma Order",{"percentDone":50,"dissolveOrder":1,"blockSize":34,"brightnessPeak":35}),
  ("Directional Sweep",{"percentDone":50,"dissolveOrder":2,"orderAngle":45,"blockSize":28}),
  ("Radial Burst",{"percentDone":50,"dissolveOrder":3,"blockSize":32,"edgeColor":"#ffb040","edgeGlowAmt":80}),
  ("Noise Melt",{"percentDone":50,"dissolveOrder":4,"blockSize":38,"softness":65}),
  ("RGB Glitch Pixels",{"percentDone":50,"chromaAmt":34,"colorShift":70,"noiseAmt":55,"blockSize":36}),
  ("Rotating Blocks",{"percentDone":50,"blockRotate":55,"blockScaleAnim":85,"blockSize":44}),
  ("Stepped Digital",{"percentDone":50,"easing":4,"scanlineAmt":65,"noiseAmt":45}),
  ("Auto Dissolve",{"animateAuto":True,"autoDuration":2.0,"percentDone":50,"blockSize":34}),
  ("Neon Edge",{"percentDone":50,"edgeColor":"#2affc8","edgeGlowAmt":110,"blockSize":30}),
  ("Subtle Pixels",{"percentDone":50,"blockSize":16,"edgeGlowAmt":14,"chromaAmt":3,"brightnessPeak":6})],
 margin=192)

effect("polar-displacement", "BCC Polar Displacement", "BCC Warp",
 "Polar coordinate warp: twist, radial waves and angular displacement around a center for vortex and tunnel effects.",
 [P("center","Center",[0.5,0.5]), F("twistAmount","Twist Amount (deg)",95,-540,540),
  F("twistRadius","Twist Radius (%)",85,10,220), F("twistFalloff","Twist Falloff (%)",55,0,100),
  F("radialAmount","Radial Displacement (px)",34,-260,260), F("radialFrequency","Radial Frequency",7,1,40),
  F("angularAmount","Angular Displacement (deg)",26,-180,180), F("angularFrequency","Angular Frequency",9,1,48),
  F("zoomAmount","Zoom Amount (%)",112,25,400), F("waveSpeed","Wave Speed (x)",0.8,0,5),
  F("rotationSpeed","Rotation Speed (deg/s)",9,-120,120), A("rotation","Rotation (deg)",0),
  F("centerShiftX","Center Shift X (px)",0,-400,400), F("centerShiftY","Center Shift Y (px)",0,-400,400),
  F("aspect","Aspect Ratio",1,0.4,2.5), F("chromaAmt","Chromatic Fringe (px)",4,0,50),
  F("edgeSoftness","Edge Softness (%)",30,0,100), C("outsideColor","Outside Color","#000000"),
  F("outsideOpacity","Outside Opacity (%)",100,0,100), F("highlightAmt","Highlight Amount (%)",12,0,150),
  F("vignetteAmt","Vignette Amount (%)",24,0,100), F("saturation","Saturation (%)",8,-100,120),
  F("contrast","Contrast (%)",8,-60,80), F("sharpenAmt","Sharpen Amount (%)",14,0,100),
  F("noiseWarp","Noise Warp (px)",12,0,140), F("noiseScale","Noise Scale (px)",130,20,600),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100),
  F("pulseAmt","Pulse Amount (%)",0,0,100), F("pulseSpeed","Pulse Speed (Hz)",1.3,0,7),
  B("invertTwist","Invert Twist",False), F("tunnelAmt","Tunnel Amount (%)",0,0,100)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec2 ctr = center + fx_uv(vec2(centerShiftX, centerShiftY));
    vec2 d = uv - ctr;
    d.x *= aurea.region.z / max(aurea.region.w, 1.0);
    d.x /= max(aspect, 0.05);
    float r = length(d) * 2.0;
    float ang = atan(d.y, d.x);
    float pulse = 1.0 + (pulseAmt / 100.0) * 0.22 * sin(t * pulseSpeed * 6.2831853);
    float fall = exp(-pow(r / max(twistRadius / 100.0, 0.05), 2.0) * mix(0.4, 2.6, twistFalloff / 100.0));
    float twist = radians(twistAmount) * fall * pulse * (invertTwist > 0.5 ? -1.0 : 1.0);
    float radialWave = sin(ang * radialFrequency + t * waveSpeed * 3.0) * radialAmount;
    float angularWave = sin(r * angularFrequency * 3.14159265 - t * waveSpeed * 2.4) * radians(angularAmount);
    float srcR = r / max(zoomAmount / 100.0, 0.05);
    srcR += radialWave / max(aurea.region.w, 1.0) * fall;
    srcR = mix(srcR, pow(max(srcR, 0.0), 1.0 + tunnelAmt / 100.0 * 0.9), tunnelAmt / 100.0);
    float srcAng = ang + twist + angularWave * fall + rotation + radians(rotationSpeed) * t;
    vec2 sd = vec2(cos(srcAng), sin(srcAng)) * srcR * 0.5;
    sd.x *= max(aspect, 0.05);
    sd.x /= aurea.region.z / max(aurea.region.w, 1.0);
    vec2 suv = ctr + sd;
    if (noiseWarp > 0.01) {
        vec2 nOff = vec2(fx_fbm(fx_px(uv) / max(noiseScale, 5.0) + vec2(t * 0.18, seed), 3),
                         fx_fbm(fx_px(uv) / max(noiseScale, 5.0) + vec2(41.0 - t * 0.14, seed), 3)) - 0.5;
        suv += fx_uv(nOff * noiseWarp * fall);
    }
    vec4 col = cx_straight(suv);
    if (chromaAmt > 0.01) {
        vec2 coff = fx_uv(normalize(d + vec2(0.0001)) * chromaAmt * fall);
        col.r = cx_straight(suv + coff).r;
        col.b = cx_straight(suv - coff).b;
    }
    if (sharpenAmt > 0.01) {
        vec3 blurC = fx_straight(cx_blur(suv, 2.5)).rgb;
        col.rgb += (col.rgb - blurC) * (sharpenAmt / 100.0);
    }
    col.rgb = cx_sat(col.rgb, 1.0 + saturation / 100.0);
    col.rgb = (col.rgb - 0.18) * (1.0 + contrast / 100.0) + 0.18;
    float hi = exp(-pow(r / 0.55, 2.0));
    col.rgb += vec3(0.75, 0.85, 1.0) * hi * (highlightAmt / 100.0) * 0.35;
    float disc = smoothstep(1.35, 1.35 - edgeSoftness / 100.0 * 0.5, r);
    col.rgb *= 1.0 - smoothstep(0.45, 1.35, r) * (vignetteAmt / 100.0);
    col.rgb = mix(outsideColor.rgb, col.rgb, disc);
    float alpha = mix(outsideOpacity / 100.0, col.a, disc);
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col.rgb, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, alpha, blendAmt / 100.0));
}""",
 [("Vortex Twist",{"twistAmount":210,"twistRadius":95,"rotationSpeed":22,"chromaAmt":9}),
  ("Gentle Swirl",{"twistAmount":55,"twistFalloff":75,"zoomAmount":104}),
  ("Radial Waves",{"radialAmount":85,"radialFrequency":11,"twistAmount":30,"waveSpeed":1.6}),
  ("Angular Ripples",{"angularAmount":70,"angularFrequency":15,"twistAmount":45}),
  ("Tunnel Zoom",{"tunnelAmt":85,"zoomAmount":165,"twistAmount":130,"vignetteAmt":55}),
  ("Counter Twist",{"invertTwist":True,"twistAmount":180,"rotationSpeed":-18}),
  ("Pulsing Polar",{"pulseAmt":85,"pulseSpeed":2.0,"twistAmount":150,"zoomAmount":125}),
  ("Oval Vortex",{"aspect":1.8,"twistAmount":190,"twistRadius":110}),
  ("Noise Warp Field",{"noiseWarp":75,"noiseScale":95,"twistAmount":80,"chromaAmt":12}),
  ("Extreme Spiral",{"twistAmount":480,"twistRadius":130,"zoomAmount":135,"saturation":35}),
  ("Subtle Polar",{"twistAmount":28,"radialAmount":14,"angularAmount":10,"zoomAmount":102}),
  ("Rotating Kaleido Feel",{"rotationSpeed":45,"angularFrequency":18,"angularAmount":55,"twistAmount":90}),
  ("Center Highlight",{"highlightAmt":85,"twistAmount":120,"vignetteAmt":48})],
 margin=256)

effect("prism", "BCC Prism", "BCC Lights",
 "Prism refraction: spectral dispersion splits the image into rainbow fringes with faceted offsets, glow and caustic sparkle.",
 [F("dispersion","Dispersion (px)",26,0,180), A("dispersionAngle","Dispersion Angle (deg)",90),
  I("spectralSteps","Spectral Steps",7,3,16), F("facetAmt","Facet Amount (%)",34,0,100),
  F("facetSize","Facet Size (px)",120,20,600), F("refraction","Refraction (%)",42,0,100),
  P("center","Center",[0.5,0.5]), F("radialAmt","Radial Dispersion (%)",38,0,100),
  F("glowAmt","Glow Amount (%)",34,0,220), F("glowRadius","Glow Radius (px)",42,2,240),
  F("highlightBoost","Highlight Boost (%)",42,0,250), F("highlightThresh","Highlight Threshold (%)",50,0,100),
  F("saturation","Saturation (%)",24,-100,150), F("contrast","Contrast (%)",10,-60,90),
  F("brightness","Brightness (%)",3,-60,80), F("causticAmt","Caustic Amount (%)",22,0,100),
  F("causticScale","Caustic Scale (px)",80,16,420), F("causticSpeed","Caustic Speed (x)",0.7,0,5),
  F("edgeProtect","Edge Protection (%)",24,0,100), F("detailKeep","Detail Keep (%)",34,0,100),
  F("vignetteAmt","Vignette Amount (%)",14,0,100), E("blendMode","Blend Mode",BLEND,0),
  F("blendAmt","Blend Amount (%)",100,0,100), F("rotationSpeed","Rotation Speed (deg/s)",0,-60,60),
  F("pulseAmt","Pulse Amount (%)",0,0,100), F("pulseSpeed","Pulse Speed (Hz)",1.4,0,7),
  F("sharpenAmt","Sharpen Amount (%)",16,0,100), F("grainAmt","Grain Amount (%)",6,0,100),
  C("tintColor","Tint Color","#ffffff"), F("tintAmt","Tint Amount (%)",0,0,100),
  F("facetRotation","Facet Rotation (deg)",0,-180,180), F("spectralBalance","Spectral Balance (%)",50,0,100)],
 r"""
vec3 cx_spectrum(float t) {
    vec3 c = 0.5 + 0.5 * cos(6.2831853 * (t * vec3(1.0, 0.92, 0.85) + vec3(0.0, 0.33, 0.67)));
    return c;
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    vec2 px = fx_px(uv);
    vec2 d = uv - center;
    float pulse = 1.0 + (pulseAmt / 100.0) * 0.3 * sin(t * pulseSpeed * 6.2831853);
    vec2 facetCell = floor(fx_rot(px, radians(facetRotation)) / max(facetSize, 4.0));
    vec2 facetOff = (fx_hash2(facetCell + seed) - 0.5) * (facetAmt / 100.0) * 46.0;
    vec2 baseOff = facetOff + normalize(d + vec2(0.0001)) * (refraction / 100.0) * 18.0 * length(d);
    int steps = int(floor(spectralSteps + 0.5));
    vec3 sum = vec3(0.0); float wsum = 0.0; float asum = 0.0;
    vec2 dir = fx_dir(dispersionAngle + radians(rotationSpeed) * t);
    vec2 radialDir = normalize(d + vec2(0.0001));
    for (int i = 0; i < 16; ++i) {
        if (i >= steps) break;
        float s = float(i) / float(max(steps - 1, 1));
        float centered = s - spectralBalance / 100.0;
        vec2 off = baseOff + (dir * (1.0 - radialAmt / 100.0) + radialDir * (radialAmt / 100.0)) * centered * dispersion * 2.0 * pulse;
        vec4 smp = cx_straight(uv + fx_uv(off));
        vec3 spec = cx_spectrum(s);
        float w = 0.35 + fx_luma(spec);
        sum += smp.rgb * spec * w * 1.55;
        asum += smp.a * w; wsum += w;
    }
    vec3 col = sum / max(wsum, 1e-5);
    col = mix(col, src.rgb, detailKeep / 100.0 * 0.42);
    if (edgeProtect > 0.01) {
        float ew = clamp(cx_edge(uv, 2.0) * 2.2, 0.0, 1.0) * edgeProtect / 100.0;
        col = mix(col, src.rgb, ew * 0.65);
    }
    if (causticAmt > 0.01) {
        float ca = fx_fbm(px / max(causticScale, 4.0) + vec2(t * causticSpeed * 0.3, seed), 4);
        float ca2 = fx_fbm(px / max(causticScale * 0.55, 4.0) - vec2(t * causticSpeed * 0.22, seed * 2.0), 3);
        float caustic = pow(clamp(1.0 - abs(ca - ca2) * 3.2, 0.0, 1.0), 3.0);
        col += cx_spectrum(fract(ca * 1.7)) * caustic * (causticAmt / 100.0) * 0.55;
    }
    if (glowAmt > 0.01) {
        vec3 hi = fx_straight(cx_blur(uv, glowRadius)).rgb;
        col += fx_bright(vec4(hi, 1.0), highlightThresh / 100.0, 0.32).rgb * (glowAmt / 100.0) * 0.85;
    }
    col += fx_bright(vec4(src.rgb, 1.0), highlightThresh / 100.0, 0.3).rgb * (highlightBoost / 100.0) * 0.55;
    if (sharpenAmt > 0.01) {
        vec3 blurC = fx_straight(cx_blur(uv, 2.5)).rgb;
        col += (col - blurC) * (sharpenAmt / 100.0);
    }
    col = cx_sat(col, 1.0 + saturation / 100.0);
    col = (col - 0.18) * (1.0 + contrast / 100.0) + 0.18 + brightness / 100.0 * 0.2;
    col = mix(col, col * tintColor.rgb * 1.5, tintAmt / 100.0);
    col += cx_grain(uv, 1.5, floor(t * 24.0)) * (grainAmt / 100.0) * 0.15;
    vec2 vd = uv - 0.5;
    col *= 1.0 - smoothstep(0.32, 0.92, length(vd)) * (vignetteAmt / 100.0);
    float alpha = clamp(asum / max(wsum, 1e-5), 0.0, 1.0);
    vec3 blended = fx_blend(src.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(src.rgb, blended, blendAmt / 100.0), mix(src.a, alpha, blendAmt / 100.0));
}""",
 [("Rainbow Split",{"dispersion":52,"spectralSteps":11,"saturation":48,"glowAmt":55}),
  ("Subtle Fringe",{"dispersion":11,"facetAmt":10,"saturation":12,"detailKeep":62}),
  ("Faceted Crystal",{"facetAmt":90,"facetSize":85,"dispersion":38,"causticAmt":55}),
  ("Radial Prism",{"radialAmt":95,"dispersion":58,"center":[0.5,0.45],"glowAmt":60}),
  ("Vertical Spectrum",{"dispersionAngle":0,"dispersion":64,"spectralSteps":13}),
  ("Caustic Light",{"causticAmt":90,"causticScale":58,"dispersion":30,"highlightBoost":85}),
  ("Rotating Prism",{"rotationSpeed":26,"dispersion":48,"pulseAmt":45}),
  ("Extreme Dispersion",{"dispersion":130,"spectralSteps":16,"saturation":70,"glowAmt":80}),
  ("Warm Tint Prism",{"tintColor":"#ffd9a8","tintAmt":55,"dispersion":36,"brightness":8}),
  ("Cool Glass",{"tintColor":"#a8d8ff","tintAmt":48,"dispersion":42,"facetAmt":55}),
  ("Edge Protected",{"edgeProtect":88,"dispersion":46,"detailKeep":55}),
  ("Pulsing Spectrum",{"pulseAmt":85,"pulseSpeed":2.1,"dispersion":55}),
  ("Fine Spectral",{"spectralSteps":16,"dispersion":34,"facetAmt":16,"sharpenAmt":34})],
 margin=320)

effect("radial-blur", "BCC Radial Blur", "BCC Blur & Sharpen",
 "Zoom/radial blur from a center point with rotational spin blur option, highlight streaks and center protection.",
 [P("center","Center",[0.5,0.5]), F("blurAmount","Blur Amount (px)",54,0,340),
  E("blurType","Blur Type",["Zoom","Spin","Zoom + Spin"],0), F("spinAmount","Spin Amount (deg)",14,-120,120),
  F("centerProtect","Center Protection (%)",42,0,100), F("protectRadius","Protection Radius (%)",30,2,100),
  F("protectFeather","Protection Feather (%)",48,0,100), F("highlightBoost","Highlight Boost (%)",34,0,250),
  F("highlightThresh","Highlight Threshold (%)",54,0,100), F("streakAmt","Streak Amount (%)",26,0,100),
  C("streakColor","Streak Color","#ffffff"), F("gammaCorrect","Gamma Correction",1.8,0.4,3),
  F("chromaAmt","Chromatic Fringe (px)",5,0,50), F("falloff","Falloff (%)",52,0,100),
  F("saturation","Saturation (%)",8,-100,120), F("brightness","Brightness (%)",3,-60,80),
  F("contrast","Contrast (%)",6,-60,80), F("vignetteAmt","Vignette Amount (%)",20,0,100),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100),
  F("detailKeep","Detail Keep (%)",22,0,100), F("noiseAmt","Noise Amount (%)",0,0,100),
  F("zoomAnim","Zoom Animation (%)",0,0,100), F("centerDriftX","Center Drift X (%)",0,-50,50),
  F("centerDriftY","Center Drift Y (%)",0,-50,50), F("sharpenAfter","Sharpen After (%)",8,0,100),
  F("trailAmt","Trail Amount (%)",18,0,100), F("trailDecay","Trail Decay (%)",62,0,100),
  F("redAmount","Red Amount (%)",100,0,200), F("blueAmount","Blue Amount (%)",100,0,200),
  B("wrapEdges","Wrap Edges",False), F("glowAmt","Glow Amount (%)",16,0,200)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec2 ctr = center + vec2(centerDriftX, centerDriftY) / 100.0 * sin(t * 0.9);
    vec2 d = uv - ctr;
    float dist = length(d * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0));
    float amt = blurAmount * (1.0 + (zoomAnim / 100.0) * 0.55 * sin(t * 2.1));
    int bt = int(floor(blurType + 0.5));
    int taps = cx_taps();
    vec3 sum = vec3(0.0); float wsum = 0.0; float asum = 0.0;
    vec3 hiSum = vec3(0.0);
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float s = float(i) / float(max(taps - 1, 1));
        float centered = s - 0.5;
        vec2 suv = uv;
        if (bt == 0 || bt == 2) suv = ctr + d * (1.0 - centered * amt / max(aurea.region.w, 1.0) * 2.2);
        if (bt == 1 || bt == 2) {
            vec2 rd = fx_rot(d, radians(spinAmount) * centered * (bt == 2 ? 0.65 : 1.0));
            suv = ctr + rd * (bt == 2 ? (1.0 - centered * amt / max(aurea.region.w, 1.0) * 1.4) : 1.0);
        }
        if (wrapEdges > 0.5) suv = fract(suv);
        vec3 rgb;
        rgb.r = cx_straight(ctr + (suv - ctr) * (redAmount / 100.0)).r;
        rgb.g = cx_straight(suv).g;
        rgb.b = cx_straight(ctr + (suv - ctr) * (blueAmount / 100.0)).b;
        float a = cx_straight(suv).a;
        float w = exp(-pow(abs(centered) * 2.0, 2.0) * mix(0.7, 3.2, falloff / 100.0));
        if (trailAmt > 0.01) w *= mix(1.0, pow(trailDecay / 100.0, s * 3.0), trailAmt / 100.0);
        sum += pow(max(rgb, vec3(0.0)), vec3(gammaCorrect)) * w;
        hiSum += fx_bright(vec4(rgb, 1.0), highlightThresh / 100.0, 0.3).rgb * w;
        asum += a * w; wsum += w;
    }
    vec3 col = pow(max(sum / max(wsum, 1e-5), vec3(0.0)), vec3(1.0 / max(gammaCorrect, 0.1)));
    vec3 hi = hiSum / max(wsum, 1e-5);
    col += hi * (highlightBoost / 100.0) * 0.85;
    col += streakColor.rgb * fx_luma(hi) * (streakAmt / 100.0) * smoothstep(0.08, 0.55, dist);
    col += hi * (glowAmt / 100.0) * 0.6;
    vec4 src = cx_straight(uv);
    col = mix(col, src.rgb, detailKeep / 100.0 * 0.45);
    if (chromaAmt > 0.01) {
        vec2 coff = fx_uv(normalize(d + vec2(0.0001)) * chromaAmt * dist);
        col.r = mix(col.r, cx_straight(uv + coff).r, 0.55);
        col.b = mix(col.b, cx_straight(uv - coff).b, 0.55);
    }
    if (sharpenAfter > 0.01) {
        vec3 blurC = fx_straight(cx_blur(uv, 2.5)).rgb;
        col += (col - blurC) * (sharpenAfter / 100.0);
    }
    float protect = smoothstep(protectRadius / 100.0, protectRadius / 100.0 * (1.0 - protectFeather / 130.0), dist) * centerProtect / 100.0;
    col = mix(col, src.rgb, protect);
    float alpha = mix(clamp(asum / max(wsum, 1e-5), 0.0, 1.0), src.a, protect);
    col = cx_sat(col, 1.0 + saturation / 100.0);
    col = (col - 0.18) * (1.0 + contrast / 100.0) + 0.18 + brightness / 100.0 * 0.2;
    col += cx_grain(uv, 1.5, floor(t * 24.0)) * (noiseAmt / 100.0) * 0.15;
    col *= 1.0 - smoothstep(0.34, 0.95, dist) * (vignetteAmt / 100.0);
    vec3 blended = fx_blend(src.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(src.rgb, blended, blendAmt / 100.0), mix(src.a, alpha, blendAmt / 100.0));
}""",
 [("Zoom Rush",{"blurAmount":120,"highlightBoost":65,"streakAmt":55,"centerProtect":55}),
  ("Spin Blur",{"blurType":1,"spinAmount":42,"blurAmount":60,"centerProtect":48}),
  ("Zoom + Spin",{"blurType":2,"blurAmount":105,"spinAmount":30,"chromaAmt":12}),
  ("Subtle Radial",{"blurAmount":24,"centerProtect":65,"highlightBoost":16}),
  ("Extreme Warp Speed",{"blurAmount":260,"streakAmt":85,"highlightBoost":95,"chromaAmt":20,"saturation":35}),
  ("Off Center Zoom",{"center":[0.3,0.65],"blurAmount":130,"centerProtect":40}),
  ("Trail Streaks",{"trailAmt":85,"trailDecay":42,"blurAmount":150,"streakAmt":65}),
  ("RGB Radial Split",{"redAmount":155,"blueAmount":55,"blurAmount":110,"chromaAmt":16}),
  ("Animated Zoom",{"zoomAnim":85,"blurAmount":95,"highlightBoost":55}),
  ("No Protection",{"centerProtect":0,"blurAmount":140,"detailKeep":5}),
  ("Center Sharp Portrait",{"centerProtect":95,"protectRadius":42,"blurAmount":95,"detailKeep":45}),
  ("Glow Radial",{"glowAmt":95,"highlightBoost":85,"blurAmount":115,"streakColor":"#ffd9a8"}),
  ("Counter Spin",{"blurType":1,"spinAmount":-48,"blurAmount":70,"vignetteAmt":42})],
 margin=320)

effect("radial-wipe", "BCC Radial Wipe", "BCC Transitions",
 "Clock-style radial wipe sweeping around a center with feathered edge, glow line and noise breakup.",
 [F("percentDone","Percent Done (%)",50,0,100), L("revealLayer","Layer to Reveal"),
  P("center","Center",[0.5,0.5]), A("startAngle","Start Angle (deg)",0),
  B("clockwise","Clockwise",True), F("feather","Feather (deg)",26,0,180),
  F("edgeGlowAmt","Edge Glow Amount (%)",42,0,220), F("edgeGlowWidth","Edge Glow Width (deg)",12,0.5,90),
  C("edgeColor","Edge Color","#ffd9a8"), F("chromaAmt","Chromatic Fringe (px)",5,0,50),
  F("noiseBreakup","Noise Breakup (%)",18,0,100), F("noiseScale","Noise Scale (px)",95,10,500),
  F("blurEdge","Edge Blur (px)",9,0,120), F("brightnessEdge","Edge Brightness (%)",20,0,150),
  B("animateAuto","Auto Animate (clip length)",False), F("autoDuration","Auto Duration (s)",1.9,0.2,10),
  E("easing","Easing",["Linear","Smooth","Ease In","Ease Out"],1),
  B("reverse","Reverse Direction",False), F("saturationEdge","Edge Saturation (%)",18,-100,120),
  F("shadowAmt","Edge Shadow (%)",16,0,100), F("grainAmt","Grain Amount (%)",8,0,100),
  F("vignetteAmt","Vignette Amount (%)",10,0,100), E("blendMode","Blend Mode",BLEND,0),
  F("blendAmt","Blend Amount (%)",100,0,100), F("edgeLineAmt","Edge Line Amount (%)",20,0,100),
  F("edgeLineWidth","Edge Line Width (deg)",2.2,0.2,30), C("edgeLineColor","Edge Line Color","#ffffff"),
  I("segments","Segments",1,1,12), F("segmentGap","Segment Gap (%)",0,0,60),
  F("radiusFade","Radius Fade (%)",12,0,100), F("distortEdge","Edge Distortion (deg)",4,0,60),
  F("midpoint","Midpoint (%)",50,10,90)],
 r"""
vec4 cx_reveal(vec2 uv) {
    if (revealLayer_connected) return fx_straight(textureLod(revealLayer, cx_edge_uv(uv), 0.0));
    vec4 s = cx_straight(uv);
    return vec4(cx_sat(s.rgb, 1.32) * vec3(1.05, 1.0, 0.92), s.a);
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    float p = percentDone / 100.0;
    if (animateAuto > 0.5) p = clamp(aurea.time.x / max(autoDuration, 0.05), 0.0, 1.0);
    if (reverse > 0.5) p = 1.0 - p;
    int ez = int(floor(easing + 0.5));
    if (ez == 1) p = p * p * (3.0 - 2.0 * p);
    else if (ez == 2) p = p * p;
    else if (ez == 3) p = 1.0 - (1.0 - p) * (1.0 - p);
    vec2 d = uv - center;
    d.x *= aurea.region.z / max(aurea.region.w, 1.0);
    float ang = atan(d.x, -d.y);
    float sweep = fract((ang - startAngle) / 6.2831853 + 1.0);
    if (clockwise < 0.5) sweep = 1.0 - sweep;
    int segs = int(floor(segments + 0.5));
    if (segs > 1) {
        float segPos = fract(sweep * float(segs));
        sweep = (floor(sweep * float(segs)) + segPos) / float(segs);
        sweep = mix(sweep, segPos, segmentGap / 100.0 * 0.5);
    }
    float noise = (fx_fbm(fx_px(uv) / max(noiseScale, 5.0) + seed * 2.9, 4) - 0.5) * (noiseBreakup / 100.0) * 0.3;
    float distort = sin(length(d) * 22.0 + t * 2.6) * radians(distortEdge) / 6.2831853;
    float radiusW = smoothstep(0.02, 0.6, length(d)) * (radiusFade / 100.0) * 0.18;
    float field = sweep + noise + distort + radiusW;
    float thresh = mix(-0.14, 1.14, p) + (midpoint / 100.0 - 0.5) * 0.16;
    float featherFrac = max(feather, 0.1) / 360.0;
    float mixT = smoothstep(thresh + featherFrac, thresh - featherFrac, field);
    float edgeBand = smoothstep(featherFrac + edgeGlowWidth / 360.0, 0.0, abs(field - thresh));
    edgeBand *= smoothstep(0.015, 0.09, length(d));
    vec4 src = blurEdge > 0.5 ? fx_straight(cx_blur(uv, blurEdge * edgeBand)) : cx_straight(uv);
    vec4 rev = cx_reveal(uv);
    vec3 col = mix(src.rgb, rev.rgb, mixT);
    float alpha = mix(src.a, rev.a, mixT);
    if (chromaAmt > 0.01) {
        vec2 tangent = normalize(vec2(-d.y, d.x) + vec2(0.0001));
        vec2 coff = fx_uv(tangent * chromaAmt * edgeBand);
        col.r = mix(col.r, cx_straight(uv + coff).r, 0.7 * edgeBand + 0.12);
        col.b = mix(col.b, cx_reveal(uv - coff).b, 0.7 * edgeBand + 0.12);
    }
    col = cx_sat(col, 1.0 + (saturationEdge / 100.0) * edgeBand);
    col *= 1.0 + (brightnessEdge / 100.0) * edgeBand;
    col += edgeColor.rgb * edgeBand * (edgeGlowAmt / 100.0) * 0.85;
    float lineBand = smoothstep(edgeLineWidth / 360.0 * 1.8, 0.0, abs(field - thresh)) * smoothstep(0.015, 0.09, length(d));
    col = mix(col, edgeLineColor.rgb, lineBand * (edgeLineAmt / 100.0));
    if (shadowAmt > 0.01) {
        float shadowBand = smoothstep(featherFrac * 2.6, featherFrac * 0.7, field - thresh);
        col *= 1.0 - shadowBand * (1.0 - mixT) * (shadowAmt / 100.0) * 0.6;
    }
    col += cx_grain(uv, 1.5, floor(t * 24.0)) * (grainAmt / 100.0) * 0.16;
    vec2 vd = uv - 0.5;
    col *= 1.0 - smoothstep(0.32, 0.92, length(vd)) * (vignetteAmt / 100.0);
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, alpha, blendAmt / 100.0));
}""",
 [("Clock Wipe",{"percentDone":50,"feather":34,"edgeGlowAmt":60}),
  ("Hard Clock",{"percentDone":50,"feather":2,"edgeLineAmt":70,"noiseBreakup":0}),
  ("Counter Clockwise",{"percentDone":50,"clockwise":False,"feather":42}),
  ("Soft Sweep",{"percentDone":50,"feather":95,"edgeGlowAmt":75,"edgeGlowWidth":30}),
  ("Segmented Fan",{"percentDone":50,"segments":6,"segmentGap":35,"feather":18}),
  ("Neon Sweep",{"percentDone":50,"edgeColor":"#2ad8ff","edgeLineColor":"#bff2ff","edgeGlowAmt":115,"edgeLineAmt":85}),
  ("Golden Sweep",{"percentDone":50,"edgeColor":"#ffb040","edgeGlowAmt":105,"brightnessEdge":50}),
  ("Noise Edge",{"percentDone":50,"noiseBreakup":85,"noiseScale":120,"feather":48}),
  ("Auto Clock",{"animateAuto":True,"autoDuration":2.4,"percentDone":50,"feather":55}),
  ("Off Center",{"percentDone":50,"center":[0.28,0.72],"feather":50,"edgeGlowAmt":70}),
  ("Chromatic Sweep",{"percentDone":50,"chromaAmt":28,"saturationEdge":60,"edgeGlowAmt":75}),
  ("Shadow Sweep",{"percentDone":50,"shadowAmt":80,"feather":28,"edgeGlowAmt":25}),
  ("Distorted Sweep",{"percentDone":50,"distortEdge":34,"noiseBreakup":45,"feather":55})],
 margin=192)

RAYS_PARAMS = lambda variant: [
  P("lightSource","Light Source",[0.5,0.42]), F("intensity","Intensity (%)",88,0,300),
  F("rayLength","Ray Length (px)",340,20,1100), E("rayStyle","Ray Style",["Detailed","Fat"],0 if variant!="puffy" else 1),
  E("look","Look",["Custom","Soft","Hard","Dreamy","Dramatic"],0),
  F("extendRays","Extend Rays (%)",38,0,100), F("contractRays","Contract Rays (%)",12,0,100),
  F("holdoutRadius","Holdout Radius (px)",26,0,320), E("colorMode","Color",["Colorize","Image","Light Matte","Alpha Matte"],0),
  C("rayColor","Ray Color","#ffd9a8"), F("colorizeAmt","Colorize Amount (%)",46,0,100),
  F("sourceThreshold","Source Threshold (%)",34,0,100), F("lightThreshold","Light Threshold (%)",10,0,100),
  F("sourceOpacity","Source Opacity (%)",100,0,100), F("lightOpacity","Light Opacity (%)",92,0,100),
  E("lightFrom","Light From",CHANNEL,0), F("softenAmt","Soften Amount (%)",30,0,100),
  E("softenType","Soften Type",["1-2-1","2-3-2","1-1-1"],1),
  F("flickerAmt","Flicker Amount (%)",8,0,100), F("flickerSpeed","Flicker Speed (Hz)",4,0,20),
  F("rotationSpeed","Rotation Speed (deg/s)",0,-60,60), F("saturation","Saturation (%)",10,-100,120),
  F("warmth","Warmth (%)",18,-100,100), E("blendMode","Blend Mode",BLEND,1),
  F("blendAmt","Blend Amount (%)",100,0,100), B("raysOnly","Rays Only View",False),
  F("detailKeep","Detail Keep (%)",55,0,100), F("diffusion","Diffusion (%)",8,0,100),
  F("glowAmt","Glow Amount (%)",26,0,200), F("glowRadius","Glow Radius (px)",52,2,280),
  F("chromaAmt","Chromatic Rays (px)",3,0,44), F("vignetteAmt","Vignette Amount (%)",14,0,100)]

RAYS_HELPER = r"""
vec3 cx_rays(vec2 uv, float variant) {
    float t = cx_time();
    vec2 px = fx_px(uv);
    vec2 lp = fx_px(lightSource);
    vec2 rel = px - lp;
    float dist = length(rel);
    float lookBoost = look < 0.5 ? 1.0 : (look < 1.5 ? 0.72 : (look < 2.5 ? 1.35 : (look < 3.5 ? 0.9 : 1.55)));
    float len = rayLength * lookBoost;
    int taps = cx_taps();
    vec3 sum = vec3(0.0); float wsum = 0.0;
    float decay = mix(2.6, 0.85, extendRays / 100.0) * (1.0 + contractRays / 100.0 * 1.6);
    float fat = rayStyle > 0.5 ? 1.0 : 0.0;
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float s = float(i) / float(max(taps - 1, 1));
        float frac = pow(s, mix(1.0, 1.7, fat * 0.6 + variant * 0.08));
        vec2 suv = lightSource + (uv - lightSource) * frac;
        if (rotationSpeed != 0.0) {
            vec2 rd = fx_rot(uv - lightSource, radians(rotationSpeed) * t * (1.0 - frac));
            suv = lightSource + rd * frac;
        }
        vec4 smp = cx_straight(suv);
        float chan = cx_chan(smp, lightFrom);
        float bright = smoothstep(sourceThreshold / 100.0, 1.0, chan);
        float w = exp(-s * decay) * (0.35 + bright * 1.5);
        if (variant > 2.5) w *= 0.55 + 0.75 * pow(0.5 + 0.5 * sin(atan(rel.y, rel.x) * 26.0 + seed), 2.0);
        vec3 lightCol = colorMode < 0.5 ? mix(smp.rgb, rayColor.rgb * (0.4 + chan), colorizeAmt / 100.0) : smp.rgb;
        sum += lightCol * bright * w;
        wsum += w;
    }
    vec3 rays = sum / max(wsum, 1e-5);
    float distFade = exp(-dist / max(len, 1.0) * 1.55);
    float holdout = smoothstep(holdoutRadius * 0.35, holdoutRadius + 30.0, dist);
    rays *= distFade * holdout;
    if (variant < 0.5) { // corona: bright ring + radial spikes
        float ring = exp(-pow((dist - len * 0.34) / max(len * 0.13, 1.0), 2.0) * 2.0);
        float spikes = pow(0.5 + 0.5 * sin(atan(rel.y, rel.x) * 36.0 + seed), 3.0);
        rays += rayColor.rgb * ring * (0.35 + spikes * 0.8) * 0.55;
    } else if (variant < 1.5) { // puffy: soft cloud modulation
        float cloud = fx_fbm(px / 150.0 + vec2(t * 0.12, seed), 4);
        rays *= 0.55 + cloud * 1.05;
        rays += rayColor.rgb * exp(-pow(dist / max(len * 0.5, 1.0), 2.0)) * 0.28;
    } else if (variant < 2.5) { // ring: hollow donut emphasis
        float ring = exp(-pow((dist - len * 0.42) / max(len * 0.09, 1.0), 2.0) * 2.4);
        rays = rays * 0.45 + rayColor.rgb * ring * (0.4 + fx_luma(rays) * 1.6);
    } else { // streaky: long thin streaks
        float streak = pow(0.5 + 0.5 * sin(atan(rel.y, rel.x) * 52.0 + seed * 3.0), 5.0);
        rays *= 0.4 + streak * 1.7;
    }
    rays = max(rays - lightThreshold / 100.0 * 0.22, vec3(0.0));
    return rays;
}
vec4 cx_rays_core(vec2 uv, float variant) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    vec3 base = src.rgb;
    if (diffusion > 0.01) base = mix(base, fx_straight(cx_blur(uv, 8.0)).rgb, diffusion / 100.0 * 0.55);
    base = mix(base, src.rgb, detailKeep / 100.0 * 0.4);
    vec3 rays = cx_rays(uv, variant);
    if (softenAmt > 0.01) {
        vec3 soft = cx_rays(uv + fx_uv(vec2(6.0, 0.0)), variant) + cx_rays(uv - fx_uv(vec2(6.0, 0.0)), variant);
        float mixW = softenType < 0.5 ? 0.28 : (softenType < 1.5 ? 0.42 : 0.55);
        rays = mix(rays, soft * 0.5, (softenAmt / 100.0) * mixW);
    }
    if (chromaAmt > 0.01) {
        vec2 coff = fx_uv(normalize(uv - lightSource + vec2(0.0001)) * chromaAmt);
        rays.r += cx_rays(uv + coff, variant).r * 0.32;
        rays.b += cx_rays(uv - coff, variant).b * 0.32;
    }
    float flick = 1.0 + (fx_noise(vec2(t * flickerSpeed, seed)) - 0.5) * (flickerAmt / 100.0) * 1.1;
    rays *= (intensity / 100.0) * (lightOpacity / 100.0) * flick * 1.55;
    if (glowAmt > 0.01) {
        vec3 hi = fx_straight(cx_blur(uv, glowRadius)).rgb;
        rays += fx_bright(vec4(hi, 1.0), sourceThreshold / 100.0, 0.32).rgb * rayColor.rgb * (glowAmt / 100.0) * 0.7;
    }
    int cm = int(floor(colorMode + 0.5));
    vec3 col;
    if (cm == 2) col = vec3(clamp(fx_luma(rays) * 1.7, 0.0, 1.0));
    else if (cm == 3) col = mix(base, rays, clamp(fx_luma(rays) * 1.8, 0.0, 1.0));
    else col = fx_blend(base * (sourceOpacity / 100.0), clamp(base + rays, 0.0, 3.5), blendMode);
    col = mix(base, col, blendAmt / 100.0);
    col = cx_sat(col, 1.0 + saturation / 100.0);
    col.r *= 1.0 + warmth / 100.0 * 0.15; col.b *= 1.0 - warmth / 100.0 * 0.15;
    vec2 vd = uv - 0.5;
    col *= 1.0 - smoothstep(0.34, 0.95, length(vd)) * (vignetteAmt / 100.0);
    float alpha = max(src.a, clamp(fx_luma(rays) * 1.5, 0.0, 1.0));
    if (cm == 3) alpha = clamp(fx_luma(rays) * 1.8, 0.0, 1.0);
    if (raysOnly > 0.5) { col = rays; alpha = clamp(fx_luma(rays) * 1.6, 0.0, 1.0); }
    return vec4(max(col, vec3(0.0)), alpha);
}
"""

for _slug, _name, _variant, _desc in [
    ("rays-corona", "BCC Rays Corona", 0.0, "Corona light rays: radial shafts with a bright spiked ring around the source, generated from a chosen image channel."),
    ("rays-puffy", "BCC Rays Puffy", 1.0, "Soft puffy light rays spreading from a source point, generated from a chosen image channel with cloud-like modulation."),
    ("rays-ring", "BCC Rays Ring", 2.0, "Ring light rays: a hollow donut of light with radial shafts generated from a chosen image channel."),
    ("rays-streaky", "BCC Rays Streaky", 3.0, "Streaky light rays: long thin shafts generated from a chosen image channel with strong angular streak modulation."),
]:
    effect(_slug, _name, "BCC Lights", _desc, RAYS_PARAMS(_slug),
     f"vec4 cx_core(vec2 uv) {{ return cx_rays_core(uv, {_variant}); }}",
     [("Golden Rays",{"intensity":125,"rayColor":"#ffb050","warmth":50,"rayLength":460}),
      ("Soft Dreamy",{"look":3,"intensity":78,"softenAmt":70,"diffusion":38,"rayLength":520}),
      ("Hard Dramatic",{"look":4,"intensity":150,"sourceThreshold":48,"rayLength":620}),
      ("Cool Moon Rays",{"rayColor":"#a8d0ff","warmth":-48,"intensity":105,"colorizeAmt":72}),
      ("Long Shafts",{"rayLength":850,"extendRays":88,"intensity":120}),
      ("Short Glow Rays",{"rayLength":180,"holdoutRadius":8,"glowAmt":85,"intensity":110}),
      ("Fat Rays",{"rayStyle":1,"intensity":115,"softenAmt":62,"rayLength":480}),
      ("Detailed Rays",{"rayStyle":0,"sourceThreshold":26,"intensity":118,"detailKeep":75}),
      ("Image Color Rays",{"colorMode":1,"colorizeAmt":0,"intensity":125,"saturation":35}),
      ("Light Matte View",{"colorMode":2,"intensity":140}),
      ("Flickering Rays",{"flickerAmt":70,"flickerSpeed":8,"intensity":135}),
      ("Rotating Rays",{"rotationSpeed":18,"intensity":120,"rayLength":520}),
      ("Rays Only",{"raysOnly":True,"intensity":155,"rayLength":560})],
     margin=512, extra=RAYS_HELPER)

effect("rectangular-wipe", "BCC Rectangular Wipe", "BCC Transitions",
 "Rectangular iris wipe expanding from a center with feathered edges, glow border, corner rounding and noise breakup.",
 [F("percentDone","Percent Done (%)",50,0,100), L("revealLayer","Layer to Reveal"),
  P("center","Center",[0.5,0.5]), F("widthScale","Width Scale (%)",100,20,300),
  F("heightScale","Height Scale (%)",100,20,300), F("cornerRadius","Corner Radius (px)",26,0,320),
  A("rotation","Rotation (deg)",0), F("feather","Feather (px)",36,0,280),
  F("edgeGlowAmt","Edge Glow Amount (%)",40,0,220), F("edgeGlowWidth","Edge Glow Width (px)",18,1,150),
  C("edgeColor","Edge Color","#ffd9a8"), F("chromaAmt","Chromatic Fringe (px)",5,0,50),
  F("noiseBreakup","Noise Breakup (%)",16,0,100), F("noiseScale","Noise Scale (px)",95,10,500),
  F("blurEdge","Edge Blur (px)",9,0,120), F("brightnessEdge","Edge Brightness (%)",18,0,150),
  B("animateAuto","Auto Animate (clip length)",False), F("autoDuration","Auto Duration (s)",1.9,0.2,10),
  E("easing","Easing",["Linear","Smooth","Ease In","Ease Out"],1),
  B("reverse","Reverse Direction",False), B("invert","Invert (Shrink In)",False),
  F("saturationEdge","Edge Saturation (%)",16,-100,120), F("shadowAmt","Edge Shadow (%)",20,0,100),
  F("shadowOffset","Shadow Offset (px)",16,0,110), F("grainAmt","Grain Amount (%)",8,0,100),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100),
  F("edgeLineAmt","Edge Line Amount (%)",18,0,100), F("edgeLineWidth","Edge Line Width (px)",3,0.5,34),
  C("edgeLineColor","Edge Line Color","#ffffff"), F("aspectLock","Aspect Lock (%)",0,0,100),
  F("midpoint","Midpoint (%)",50,10,90)],
 r"""
vec4 cx_reveal(vec2 uv) {
    if (revealLayer_connected) return fx_straight(textureLod(revealLayer, cx_edge_uv(uv), 0.0));
    vec4 s = cx_straight(uv);
    return vec4(cx_sat(s.rgb, 1.32) * vec3(1.05, 1.0, 0.92), s.a);
}
float cx_rbox(vec2 p, vec2 b, float r) {
    vec2 q = abs(p) - b + r;
    return length(max(q, vec2(0.0))) + min(max(q.x, q.y), 0.0) - r;
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    float p = percentDone / 100.0;
    if (animateAuto > 0.5) p = clamp(aurea.time.x / max(autoDuration, 0.05), 0.0, 1.0);
    if (reverse > 0.5) p = 1.0 - p;
    int ez = int(floor(easing + 0.5));
    if (ez == 1) p = p * p * (3.0 - 2.0 * p);
    else if (ez == 2) p = p * p;
    else if (ez == 3) p = 1.0 - (1.0 - p) * (1.0 - p);
    vec2 px = fx_px(uv);
    vec2 ctr = fx_px(center);
    vec2 local = fx_rot(px - ctr, -rotation);
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 halfSize = aurea.region.zw * 0.5 * mix(vec2(widthScale, heightScale) / 100.0, vec2(1.0), aspectLock / 100.0);
    float grow = mix(-0.25, 1.45, p) + (midpoint / 100.0 - 0.5) * 0.2;
    float sdf = cx_rbox(local, halfSize * grow, cornerRadius * clamp(grow, 0.05, 1.2));
    float noise = (fx_fbm(px / max(noiseScale, 5.0) + seed * 3.7, 4) - 0.5) * (noiseBreakup / 100.0) * 130.0;
    sdf += noise;
    float mixT = smoothstep(feather, -feather, sdf);
    if (invert > 0.5) mixT = 1.0 - mixT;
    float edgeBand = smoothstep(feather + edgeGlowWidth, 0.0, abs(sdf));
    vec4 src = blurEdge > 0.5 ? fx_straight(cx_blur(uv, blurEdge * edgeBand)) : cx_straight(uv);
    vec4 rev = cx_reveal(uv);
    vec3 col = mix(src.rgb, rev.rgb, mixT);
    float alpha = mix(src.a, rev.a, mixT);
    if (chromaAmt > 0.01) {
        vec2 coff = fx_uv(normalize(local + vec2(0.001)) * chromaAmt * edgeBand);
        col.r = mix(col.r, cx_straight(uv + coff).r, 0.7 * edgeBand + 0.12);
        col.b = mix(col.b, cx_reveal(uv - coff).b, 0.7 * edgeBand + 0.12);
    }
    col = cx_sat(col, 1.0 + (saturationEdge / 100.0) * edgeBand);
    col *= 1.0 + (brightnessEdge / 100.0) * edgeBand;
    col += edgeColor.rgb * edgeBand * (edgeGlowAmt / 100.0) * 0.85;
    float lineBand = smoothstep(edgeLineWidth * 1.8, 0.0, abs(sdf));
    col = mix(col, edgeLineColor.rgb, lineBand * (edgeLineAmt / 100.0));
    if (shadowAmt > 0.01) {
        float shadowSdf = cx_rbox(local - vec2(shadowOffset, shadowOffset * 1.25), halfSize * grow, cornerRadius);
        float shadowBand = smoothstep(feather * 1.8, 0.0, shadowSdf) * (1.0 - mixT);
        col *= 1.0 - shadowBand * (shadowAmt / 100.0) * 0.65;
    }
    col += cx_grain(uv, 1.5, floor(t * 24.0)) * (grainAmt / 100.0) * 0.16;
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, alpha, blendAmt / 100.0));
}""",
 [("Soft Iris",{"percentDone":50,"feather":85,"cornerRadius":70,"edgeGlowAmt":75}),
  ("Hard Rectangle",{"percentDone":50,"feather":3,"cornerRadius":0,"edgeLineAmt":65,"noiseBreakup":0}),
  ("Wide Letterbox",{"percentDone":50,"widthScale":170,"heightScale":55,"feather":55}),
  ("Tall Portrait",{"percentDone":50,"widthScale":55,"heightScale":170,"feather":55}),
  ("Rotated Iris",{"percentDone":50,"rotation":28,"cornerRadius":45,"feather":60,"edgeGlowAmt":70}),
  ("Neon Border",{"percentDone":50,"edgeColor":"#2ad8ff","edgeLineColor":"#c8f4ff","edgeGlowAmt":115,"edgeLineAmt":90}),
  ("Golden Border",{"percentDone":50,"edgeColor":"#ffb040","edgeGlowAmt":105,"brightnessEdge":50}),
  ("Noise Edge",{"percentDone":50,"noiseBreakup":85,"noiseScale":125,"feather":65}),
  ("Shadow Iris",{"percentDone":50,"shadowAmt":85,"shadowOffset":34,"feather":30}),
  ("Shrink In",{"percentDone":50,"invert":True,"feather":60,"edgeGlowAmt":65}),
  ("Auto Iris",{"animateAuto":True,"autoDuration":2.3,"percentDone":50,"feather":80}),
  ("Chromatic Border",{"percentDone":50,"chromaAmt":28,"saturationEdge":60,"edgeGlowAmt":80}),
  ("Round Corners",{"percentDone":50,"cornerRadius":190,"feather":70,"edgeGlowAmt":65})],
 margin=192)

effect("ripple", "BCC Ripple", "BCC Warp",
 "Water ripple displacement: concentric waves from a center with refraction shading, chromatic split and decaying amplitude.",
 [P("center","Center",[0.5,0.5]), F("amplitude","Amplitude (px)",26,0,220),
  F("wavelength","Wavelength (px)",74,8,420), F("waveSpeed","Wave Speed (x)",1.1,0,6),
  F("decay","Decay (%)",42,0,100), F("radius","Radius (%)",95,15,240),
  E("waveShape","Wave Shape",["Sine","Sharp Crest","Sawtooth","Square Soft"],0),
  F("refraction","Refraction (%)",55,0,100), F("highlightAmt","Highlight Amount (%)",34,0,180),
  C("highlightColor","Highlight Color","#cfe8ff"), F("shadowAmt","Shadow Amount (%)",26,0,100),
  F("chromaAmt","Chromatic Fringe (px)",4,0,50), F("secondSourceAmt","Second Source Amount (%)",0,0,100),
  P("secondCenter","Second Center",[0.72,0.68]), F("secondPhase","Second Phase (deg)",90,-360,360),
  F("noiseWarp","Noise Warp (px)",9,0,120), F("noiseScale","Noise Scale (px)",120,20,600),
  F("saturation","Saturation (%)",8,-100,120), F("contrast","Contrast (%)",7,-60,80),
  F("sharpenAmt","Sharpen Amount (%)",14,0,100), F("vignetteAmt","Vignette Amount (%)",16,0,100),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100),
  F("pulseAmt","Pulse Amount (%)",18,0,100), F("pulseSpeed","Pulse Speed (Hz)",0.9,0,6),
  F("centerShiftX","Center Shift X (px)",0,-400,400), F("centerShiftY","Center Shift Y (px)",0,-400,400),
  F("aspect","Aspect Ratio",1,0.4,2.5), F("edgeSoftness","Edge Softness (%)",38,0,100),
  C("outsideColor","Outside Color","#000000"), F("outsideOpacity","Outside Opacity (%)",100,0,100),
  F("detailKeep","Detail Keep (%)",28,0,100)],
 r"""
float cx_wave(float phase) {
    int ws = int(floor(waveShape + 0.5));
    if (ws == 1) return pow(0.5 + 0.5 * sin(phase), 2.6) * 2.0 - 1.0;
    if (ws == 2) return fract(phase / 6.2831853) * 2.0 - 1.0;
    if (ws == 3) return tanh(sin(phase) * 2.4);
    return sin(phase);
}
vec2 cx_ripple_off(vec2 uv, vec2 ctr, float phaseOff, float t, out float height) {
    vec2 d = uv - ctr;
    d.x *= aurea.region.z / max(aurea.region.w, 1.0);
    d.x /= max(aspect, 0.05);
    float distPx = length(d) * aurea.region.w;
    float rNorm = length(d) * 2.0 / max(radius / 100.0, 0.05);
    float fall = exp(-rNorm * mix(0.15, 2.4, decay / 100.0)) * smoothstep(1.45, 1.45 - edgeSoftness / 100.0 * 0.7, rNorm);
    float phase = distPx / max(wavelength, 2.0) * 6.2831853 - t * waveSpeed * 4.4 + phaseOff;
    height = cx_wave(phase) * fall;
    vec2 dir = length(d) > 0.0001 ? normalize(d) : vec2(0.0);
    dir.x *= max(aspect, 0.05);
    dir.x /= aurea.region.z / max(aurea.region.w, 1.0);
    return dir * height * amplitude;
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec2 ctr = center + fx_uv(vec2(centerShiftX, centerShiftY));
    float pulse = 1.0 + (pulseAmt / 100.0) * 0.35 * sin(t * pulseSpeed * 6.2831853);
    float h1; vec2 off = cx_ripple_off(uv, ctr, 0.0, t, h1) * pulse;
    float height = h1;
    if (secondSourceAmt > 0.01) {
        float h2; vec2 off2 = cx_ripple_off(uv, secondCenter, radians(secondPhase), t, h2);
        off += off2 * (secondSourceAmt / 100.0);
        height += h2 * (secondSourceAmt / 100.0);
    }
    if (noiseWarp > 0.01) {
        vec2 nOff = vec2(fx_fbm(fx_px(uv) / max(noiseScale, 5.0) + vec2(t * 0.16, seed), 3),
                         fx_fbm(fx_px(uv) / max(noiseScale, 5.0) + vec2(37.0 - t * 0.12, seed), 3)) - 0.5;
        off += nOff * noiseWarp;
    }
    vec2 suv = uv + fx_uv(off * (0.35 + refraction / 100.0));
    vec4 col = cx_straight(suv);
    if (chromaAmt > 0.01) {
        vec2 coff = fx_uv(normalize(off + vec2(0.001)) * chromaAmt * abs(height));
        col.r = cx_straight(suv + coff).r;
        col.b = cx_straight(suv - coff).b;
    }
    col.rgb = mix(col.rgb, cx_straight(uv).rgb, detailKeep / 100.0 * 0.4);
    if (sharpenAmt > 0.01) {
        vec3 blurC = fx_straight(cx_blur(suv, 2.5)).rgb;
        col.rgb += (col.rgb - blurC) * (sharpenAmt / 100.0);
    }
    float crest = smoothstep(0.35, 0.95, height);
    float trough = smoothstep(-0.35, -0.95, height);
    col.rgb += highlightColor.rgb * crest * (highlightAmt / 100.0) * 0.42;
    col.rgb *= 1.0 - trough * (shadowAmt / 100.0) * 0.55;
    col.rgb = cx_sat(col.rgb, 1.0 + saturation / 100.0);
    col.rgb = (col.rgb - 0.18) * (1.0 + contrast / 100.0) + 0.18;
    vec2 d = uv - ctr;
    float rNorm = length(d * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0)) * 2.0 / max(radius / 100.0, 0.05);
    float disc = smoothstep(1.5, 1.5 - edgeSoftness / 100.0 * 0.7, rNorm);
    col.rgb *= 1.0 - smoothstep(0.5, 1.45, rNorm) * (vignetteAmt / 100.0);
    col.rgb = mix(outsideColor.rgb, col.rgb, disc);
    float alpha = mix(outsideOpacity / 100.0, col.a, disc);
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col.rgb, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, alpha, blendAmt / 100.0));
}""",
 [("Pond Ripple",{"amplitude":34,"wavelength":82,"waveSpeed":1.3,"highlightAmt":55}),
  ("Gentle Water",{"amplitude":13,"wavelength":120,"decay":65,"highlightAmt":22}),
  ("Shockwave",{"amplitude":72,"wavelength":150,"decay":22,"pulseAmt":65,"chromaAmt":14}),
  ("Sharp Crests",{"waveShape":1,"amplitude":44,"highlightAmt":80,"shadowAmt":50}),
  ("Dual Sources",{"secondSourceAmt":85,"secondPhase":140,"amplitude":36}),
  ("Sawtooth Waves",{"waveShape":2,"amplitude":40,"wavelength":64}),
  ("Square Soft Waves",{"waveShape":3,"amplitude":42,"wavelength":95}),
  ("Oval Ripple",{"aspect":1.9,"amplitude":38,"radius":120}),
  ("Noise Disturbed",{"noiseWarp":55,"noiseScale":85,"amplitude":32}),
  ("Extreme Distortion",{"amplitude":120,"wavelength":58,"refraction":95,"chromaAmt":22}),
  ("Subtle Shimmer",{"amplitude":8,"wavelength":52,"highlightAmt":38,"waveSpeed":2.2}),
  ("Slow Heavy Waves",{"wavelength":210,"amplitude":52,"waveSpeed":0.45,"decay":30}),
  ("Pulsing Rings",{"pulseAmt":90,"pulseSpeed":1.8,"amplitude":48,"highlightAmt":70})],
 margin=256)

effect("swish-pan", "BCC Swish Pan", "BCC Transitions",
 "Whip-pan transition: the frame streaks horizontally with motion blur and chromatic split into the reveal layer.",
 [F("percentDone","Percent Done (%)",50,0,100), L("revealLayer","Layer to Reveal"),
  A("panAngle","Pan Angle (deg)",90), F("panDistance","Pan Distance (%)",130,20,400),
  F("blurLength","Blur Length (px)",150,0,520), F("blurCurve","Blur Curve (%)",55,0,100),
  F("chromaAmt","Chromatic Split (px)",12,0,80), F("brightnessPeak","Brightness Peak (%)",22,0,180),
  F("saturationPeak","Saturation Peak (%)",18,-100,140), F("zoomAmt","Zoom Amount (%)",6,0,50),
  P("zoomCenter","Zoom Center",[0.5,0.5]), F("streakAmt","Streak Amount (%)",30,0,100),
  F("glowAmt","Glow Amount (%)",24,0,200), F("glowThresh","Glow Threshold (%)",55,0,100),
  C("glowColor","Glow Color","#ffffff"), F("shakeAmt","Shake Amount (px)",7,0,60),
  F("shakeSpeed","Shake Speed (Hz)",11,1,32), B("animateAuto","Auto Animate (clip length)",False),
  F("autoDuration","Auto Duration (s)",1.3,0.2,10), E("easing","Easing",["Linear","Smooth","Ease In","Ease Out","Ease In Out"],4),
  F("midpoint","Midpoint (%)",50,10,90), E("blendMode","Blend Mode",BLEND,0),
  F("blendAmt","Blend Amount (%)",100,0,100), B("reverse","Reverse Direction",False),
  F("grainAmt","Grain Amount (%)",10,0,100), F("vignettePeak","Vignette at Peak (%)",18,0,100),
  F("trailAmt","Trail Amount (%)",34,0,100), F("trailDecay","Trail Decay (%)",58,0,100),
  F("holdIn","Hold In (%)",0,0,50), F("holdOut","Hold Out (%)",0,0,50),
  F("crossfade","Crossfade Softness (%)",48,0,100), F("verticalDrift","Vertical Drift (%)",0,-60,60)],
 r"""
vec4 cx_reveal(vec2 uv) {
    if (revealLayer_connected) return fx_straight(textureLod(revealLayer, cx_edge_uv(uv), 0.0));
    vec4 s = cx_straight(uv);
    return vec4(cx_sat(s.rgb, 1.32) * vec3(1.04, 1.0, 0.93), s.a);
}
vec4 cx_pan_sample(vec2 uv, vec2 dir, float offsetPx, float blurPx, bool isReveal) {
    vec2 base = uv + fx_uv(dir * offsetPx);
    if (blurPx < 0.5) return isReveal ? cx_reveal(base) : cx_straight(base);
    int taps = cx_taps(); vec4 sum = vec4(0.0); float wsum = 0.0;
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float s = float(i) / float(max(taps - 1, 1)) * 2.0 - 1.0;
        float w = exp(-s * s * 2.1);
        if (trailAmt > 0.01) w *= mix(1.0, pow(trailDecay / 100.0, (s + 1.0) * 1.8), trailAmt / 100.0);
        vec2 suv = base + fx_uv(dir * s * blurPx);
        sum += (isReveal ? cx_reveal(suv) : cx_straight(suv)) * w; wsum += w;
    }
    return sum / max(wsum, 1e-5);
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    float p = percentDone / 100.0;
    if (animateAuto > 0.5) p = clamp(aurea.time.x / max(autoDuration, 0.05), 0.0, 1.0);
    if (reverse > 0.5) p = 1.0 - p;
    p = clamp((p - holdIn / 100.0) / max(1.0 - (holdIn + holdOut) / 100.0, 0.05), 0.0, 1.0);
    int ez = int(floor(easing + 0.5));
    if (ez == 1) p = p * p * (3.0 - 2.0 * p);
    else if (ez == 2) p = p * p;
    else if (ez == 3) p = 1.0 - (1.0 - p) * (1.0 - p);
    else if (ez == 4) p = p < 0.5 ? 2.0 * p * p : 1.0 - pow(-2.0 * p + 2.0, 2.0) * 0.5;
    float mid = midpoint / 100.0;
    float bell = exp(-pow((p - mid) / max(0.15 + blurCurve / 300.0, 0.05), 2.0));
    vec2 dir = fx_dir(panAngle);
    vec2 perp = vec2(-dir.y, dir.x);
    float distPx = panDistance / 100.0 * aurea.region.w;
    float srcOff = -distPx * smoothstep(0.0, mid, p);
    float revOff = distPx * (1.0 - smoothstep(mid, 1.0, p));
    vec2 shake = (fx_hash2(vec2(floor(t * shakeSpeed), seed)) - 0.5) * shakeAmt * bell;
    float zoom = 1.0 + (zoomAmt / 100.0) * bell;
    vec2 zuv = zoomCenter + (uv - zoomCenter) / zoom + fx_uv(shake + perp * verticalDrift * bell);
    vec4 srcC = cx_pan_sample(zuv, dir, srcOff, blurLength * bell, false);
    vec4 revC = cx_pan_sample(zuv, dir, revOff, blurLength * bell * 0.92, true);
    float soft = crossfade / 100.0;
    float mixT = smoothstep(mid - 0.26 * soft - 0.001, mid + 0.26 * soft + 0.001, p);
    vec4 col = mix(srcC, revC, mixT);
    if (chromaAmt > 0.01 && bell > 0.01) {
        vec2 coff = fx_uv(dir * chromaAmt * bell);
        col.r = mix(col.r, cx_straight(uv + coff).r, 0.72);
        col.b = mix(col.b, cx_reveal(uv - coff).b, 0.72);
    }
    col.rgb *= 1.0 + (brightnessPeak / 100.0) * bell;
    col.rgb = cx_sat(col.rgb, 1.0 + (saturationPeak / 100.0) * bell);
    if (streakAmt > 0.01 || glowAmt > 0.01) {
        vec3 hi = fx_bright(vec4(col.rgb, 1.0), glowThresh / 100.0, 0.32).rgb;
        col.rgb += hi * glowColor.rgb * ((streakAmt + glowAmt) / 100.0) * bell * 0.65;
    }
    vec2 vd = uv - 0.5;
    col.rgb *= 1.0 - smoothstep(0.3, 0.9, length(vd)) * (vignettePeak / 100.0) * bell;
    col.rgb += cx_grain(uv, 1.5, floor(t * 24.0)) * (grainAmt / 100.0) * 0.17 * (0.3 + bell);
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col.rgb, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, col.a, blendAmt / 100.0));
}""",
 [("Whip Pan Right",{"percentDone":50,"blurLength":230,"panDistance":170,"chromaAmt":20,"shakeAmt":12}),
  ("Whip Pan Left",{"percentDone":50,"reverse":True,"blurLength":220,"panDistance":165}),
  ("Vertical Swish",{"percentDone":50,"panAngle":0,"blurLength":210,"panDistance":160}),
  ("Diagonal Swish",{"percentDone":50,"panAngle":45,"blurLength":240,"verticalDrift":18}),
  ("Subtle Pan",{"percentDone":50,"blurLength":70,"panDistance":75,"brightnessPeak":8,"shakeAmt":2}),
  ("Extreme Streak",{"percentDone":50,"blurLength":420,"streakAmt":85,"glowAmt":70,"chromaAmt":32}),
  ("Auto Whip",{"animateAuto":True,"autoDuration":0.9,"percentDone":50,"blurLength":260}),
  ("Trail Pan",{"trailAmt":88,"trailDecay":40,"blurLength":280,"percentDone":50}),
  ("Flash Pan",{"brightnessPeak":110,"glowAmt":95,"glowThresh":32,"percentDone":50,"blurLength":200}),
  ("Chroma Rush",{"chromaAmt":48,"saturationPeak":60,"percentDone":50,"blurLength":240}),
  ("Shaky Handheld",{"shakeAmt":30,"shakeSpeed":16,"percentDone":50,"blurLength":180}),
  ("Zoom Swish",{"zoomAmt":34,"percentDone":50,"blurLength":230,"panDistance":150}),
  ("Hard Cut Pan",{"crossfade":8,"easing":0,"percentDone":50,"blurLength":190})],
 margin=384)

effect("three-strip-color", "BCC Three Strip Color", "BCC Film Style",
 "Technicolor three-strip process: separate red/green/blue records printed with dye transfer, saturated primaries and registration fringing.",
 [F("amount","Amount (%)",78,0,100), F("saturation","Saturation (%)",38,-100,180),
  F("contrast","Contrast (%)",24,-60,100), F("redRecord","Red Record (%)",108,0,200),
  F("greenRecord","Green Record (%)",100,0,200), F("blueRecord","Blue Record (%)",112,0,200),
  F("cyanDye","Cyan Dye (%)",100,0,200), F("magentaDye","Magenta Dye (%)",102,0,200),
  F("yellowDye","Yellow Dye (%)",98,0,200), F("registration","Registration Offset (px)",2.2,0,40),
  A("registrationAngle","Registration Angle (deg)",24), F("blackDensity","Black Density (%)",30,0,100),
  F("highlightWarmth","Highlight Warmth (%)",26,-100,100), F("shadowCoolness","Shadow Coolness (%)",22,-100,100),
  F("skinProtect","Skin Protection (%)",34,0,100), F("grainAmount","Grain Amount (%)",26,0,100),
  F("grainSize","Grain Size (px)",1.8,0.5,8), F("halationAmt","Halation Amount (%)",16,0,100),
  C("halationColor","Halation Color","#ff4218"), F("bloomAmt","Bloom Amount (%)",14,0,200),
  F("fadeAmt","Fade Amount (%)",6,0,70), F("vignetteAmt","Vignette Amount (%)",22,0,100),
  F("gateWeave","Gate Weave (px)",2,0,30), F("flickerAmt","Flicker Amount (%)",6,0,100),
  F("flickerSpeed","Flicker Speed (Hz)",10,1,30), E("blendMode","Blend Mode",BLEND,0),
  F("blendAmt","Blend Amount (%)",100,0,100), F("detailKeep","Detail Keep (%)",32,0,100),
  F("softness","Softness (px)",2.4,0,24), F("crossover","Dye Crossover (%)",34,0,100),
  F("primaryBoost","Primary Boost (%)",30,0,100), F("gammaPrint","Print Gamma",1.12,0.5,2.2)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec2 weave = (fx_hash2(vec2(floor(t * 16.0), seed)) - 0.5) * gateWeave;
    vec2 buv = uv + fx_uv(weave);
    vec4 src = cx_straight(buv);
    vec2 reg = fx_uv(fx_dir(registrationAngle) * registration);
    vec3 records;
    records.r = cx_straight(buv + reg).r * redRecord / 100.0;
    records.g = cx_straight(buv).g * greenRecord / 100.0;
    records.b = cx_straight(buv - reg).b * blueRecord / 100.0;
    if (softness > 0.5) records = mix(records, fx_straight(cx_blur(buv, softness)).rgb, 0.42);
    records = pow(max(records, vec3(0.0)), vec3(gammaPrint));
    float cross = crossover / 100.0;
    vec3 dye = vec3(pow(max(records.r, 0.0), 1.0 + cross * 0.14),
                    pow(max(records.g, 0.0), 1.0 - cross * 0.04),
                    pow(max(records.b, 0.0), 1.0 + cross * 0.2));
    // Dye transfer: cyan dye controls red, magenta green, yellow blue.
    vec3 col;
    col.r = pow(clamp(dye.r, 0.0, 1.6), cyanDye / 100.0);
    col.g = pow(clamp(dye.g, 0.0, 1.6), magentaDye / 100.0);
    col.b = pow(clamp(dye.b, 0.0, 1.6), yellowDye / 100.0);
    float luma = fx_luma(col);
    col = mix(col, col * col * 1.35, blackDensity / 100.0 * (1.0 - smoothstep(0.0, 0.5, luma)));
    vec3 hsv = fx_rgb2hsv(max(col, vec3(0.0)));
    float primaryW = smoothstep(0.25, 0.75, hsv.y);
    col = cx_sat(col, 1.0 + (saturation / 100.0) + primaryW * (primaryBoost / 100.0) * 0.55);
    col = (col - 0.18) * (1.0 + contrast / 100.0) + 0.18;
    vec3 srcHsv = fx_rgb2hsv(max(src.rgb, vec3(0.0)));
    float skinW = smoothstep(0.12, 0.02, abs(srcHsv.x - 0.06)) * smoothstep(0.08, 0.3, srcHsv.y);
    col = mix(col, src.rgb * 1.06, skinW * skinProtect / 100.0);
    float l2 = fx_luma(col);
    col.r *= 1.0 + (highlightWarmth / 100.0) * smoothstep(0.5, 1.0, l2) * 0.22;
    col.b *= 1.0 - (highlightWarmth / 100.0) * smoothstep(0.5, 1.0, l2) * 0.18;
    col.b *= 1.0 + (shadowCoolness / 100.0) * (1.0 - smoothstep(0.0, 0.45, l2)) * 0.25;
    col.r *= 1.0 - (shadowCoolness / 100.0) * (1.0 - smoothstep(0.0, 0.45, l2)) * 0.14;
    col = mix(col, col * (1.0 - fadeAmt / 180.0) + fadeAmt / 220.0, fadeAmt / 100.0);
    col = mix(col, src.rgb, detailKeep / 100.0 * 0.38);
    if (bloomAmt > 0.01) {
        vec3 hi = fx_straight(cx_blur(buv, 38.0)).rgb;
        col += fx_bright(vec4(hi, 1.0), 0.5, 0.32).rgb * (bloomAmt / 100.0) * 0.7;
    }
    if (halationAmt > 0.01) {
        vec3 hi = fx_straight(cx_blur(buv, 24.0)).rgb;
        col += halationColor.rgb * smoothstep(0.52, 1.0, fx_luma(hi)) * (halationAmt / 100.0) * 0.55;
    }
    col *= 1.0 + (fx_noise(vec2(t * flickerSpeed, seed)) - 0.5) * (flickerAmt / 100.0) * 0.5;
    col += cx_grain(uv, grainSize, floor(t * 24.0)) * (grainAmount / 100.0) * 0.18;
    vec2 vd = uv - 0.5; vd.x *= aurea.region.z / max(aurea.region.w, 1.0);
    col *= 1.0 - smoothstep(0.32, 0.95, length(vd)) * (vignetteAmt / 100.0);
    vec3 outCol = mix(src.rgb, max(col, vec3(0.0)), amount / 100.0);
    vec3 blended = fx_blend(src.rgb, outCol, blendMode);
    return vec4(mix(src.rgb, blended, blendAmt / 100.0), src.a);
}""",
 [("Golden Age Technicolor",{"amount":92,"saturation":55,"primaryBoost":55,"registration":3.2,"grainAmount":34}),
  ("Musical Bright",{"saturation":72,"contrast":32,"bloomAmt":42,"highlightWarmth":48,"amount":95}),
  ("Muted Print",{"amount":62,"saturation":12,"fadeAmt":24,"contrast":12,"grainAmount":42}),
  ("Misregistered",{"registration":13,"registrationAngle":65,"amount":90,"saturation":48}),
  ("Deep Dyes",{"cyanDye":135,"magentaDye":130,"yellowDye":125,"blackDensity":58,"contrast":38}),
  ("Pastel Three Strip",{"saturation":-8,"fadeAmt":30,"amount":70,"highlightWarmth":38,"contrast":6}),
  ("Skin Friendly",{"skinProtect":82,"saturation":34,"amount":85}),
  ("Cool Shadows Warm Highlights",{"shadowCoolness":70,"highlightWarmth":72,"amount":90,"saturation":45}),
  ("Faded Archive",{"fadeAmt":48,"grainAmount":62,"vignetteAmt":48,"saturation":8,"gateWeave":6}),
  ("Primary Pop",{"primaryBoost":95,"saturation":68,"contrast":36,"amount":100}),
  ("Subtle Process",{"amount":38,"saturation":16,"registration":1,"grainAmount":14}),
  ("Halation Print",{"halationAmt":65,"bloomAmt":55,"amount":88}),
  ("Noir Technicolor",{"saturation":-55,"contrast":48,"blackDensity":70,"amount":92,"vignetteAmt":55})],
 margin=160)

effect("tilt-shift", "BCC Tilt-Shift", "BCC Blur & Sharpen",
 "Miniature tilt-shift: a sharp focus band with graduated lens blur above and below, saturation boost and vignette for the model look.",
 [P("focusCenter","Focus Center",[0.5,0.52]), F("focusBand","Focus Band (%)",30,3,100),
  A("bandAngle","Band Angle (deg)",0), F("blurRadius","Blur Radius (px)",42,0,240),
  F("blurGradient","Blur Gradient (%)",58,0,100), E("apertureShape","Aperture Shape",["Disc","Hexagon","Octagon","Square"],0),
  F("highlightBoost","Highlight Boost (%)",42,0,250), F("highlightThresh","Highlight Threshold (%)",54,0,100),
  F("saturation","Saturation (%)",34,-100,150), F("contrast","Contrast (%)",16,-60,90),
  F("brightness","Brightness (%)",5,-60,80), F("vignetteAmt","Vignette Amount (%)",30,0,100),
  F("vignetteSize","Vignette Size (%)",72,10,150), F("topBlur","Top Blur (%)",108,0,250),
  F("bottomBlur","Bottom Blur (%)",96,0,250), F("bandSoftness","Band Softness (%)",46,0,100),
  F("chromaAmt","Chromatic Fringe (px)",3,0,44), F("detailKeep","Detail Keep (%)",30,0,100),
  F("gammaCorrect","Gamma Correction",1.8,0.4,3), F("bloomAmt","Bloom Amount (%)",16,0,200),
  F("bloomRadius","Bloom Radius (px)",46,2,240), E("blendMode","Blend Mode",BLEND,0),
  F("blendAmt","Blend Amount (%)",100,0,100), F("noiseAmt","Noise Amount (%)",0,0,100),
  F("focusDrift","Focus Drift (%)",0,0,100), F("driftSpeed","Drift Speed (x)",0.5,0,4),
  F("sharpenBand","Sharpen In Band (%)",22,0,100), F("edgeBrightness","Bokeh Edge Brightness (%)",26,0,100),
  A("apertureRotation","Aperture Rotation (deg)",0), F("miniatureAmt","Miniature Amount (%)",65,0,100),
  F("warmth","Warmth (%)",10,-100,100), F("grainAmt","Grain Amount (%)",8,0,100)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    vec2 ctr = focusCenter + vec2(0.0, sin(t * driftSpeed * 1.7) * focusDrift / 100.0 * 0.14);
    vec2 d = fx_rot(uv - ctr, -bandAngle);
    float bandHalf = focusBand / 200.0;
    float grad = smoothstep(bandHalf * (1.0 - bandSoftness / 140.0), bandHalf + blurGradient / 100.0 * 0.42, abs(d.y));
    float sideScale = d.y < 0.0 ? topBlur / 100.0 : bottomBlur / 100.0;
    float radius = blurRadius * grad * sideScale * (0.45 + miniatureAmt / 100.0 * 0.75);
    vec3 col; float alpha = src.a;
    if (radius < 0.6) {
        col = src.rgb;
        if (sharpenBand > 0.01) {
            vec3 blurC = fx_straight(cx_blur(uv, 2.5)).rgb;
            col += (col - blurC) * (sharpenBand / 100.0);
        }
    } else {
        int taps = cx_taps();
        vec3 sum = vec3(0.0); float wsum = 0.0; float asum = 0.0;
        for (int i = 0; i < 64; ++i) {
            if (i >= taps) break;
            float tt = (float(i) + 0.5) / float(taps);
            float a = float(i) * 2.39996323 + apertureRotation;
            float r = sqrt(tt);
            int shape = int(floor(apertureShape + 0.5));
            if (shape > 0) {
                float sides = shape == 1 ? 6.0 : (shape == 2 ? 8.0 : 4.0);
                float sector = 6.2831853 / sides;
                float m = mod(a, sector) - sector * 0.5;
                r *= cos(sector * 0.5) / max(cos(m), 0.25);
            }
            vec2 suv = uv + fx_uv(vec2(cos(a), sin(a)) * r * radius);
            vec4 smp = cx_straight(suv);
            float hi = smoothstep(highlightThresh / 100.0, 1.0, fx_luma(smp.rgb));
            float w = (0.72 + (edgeBrightness / 100.0) * r * 1.1) * (1.0 + hi * (highlightBoost / 100.0) * 2.0);
            sum += pow(max(smp.rgb, vec3(0.0)), vec3(gammaCorrect)) * w;
            asum += smp.a * w; wsum += w;
        }
        col = pow(max(sum / max(wsum, 1e-5), vec3(0.0)), vec3(1.0 / max(gammaCorrect, 0.1)));
        alpha = clamp(asum / max(wsum, 1e-5), 0.0, 1.0);
    }
    col = mix(col, src.rgb, detailKeep / 100.0 * 0.4 * (1.0 - grad));
    if (chromaAmt > 0.01) {
        vec2 coff = fx_uv(vec2(0.0, chromaAmt * grad));
        col.r = mix(col.r, cx_straight(uv + coff).r, 0.5);
        col.b = mix(col.b, cx_straight(uv - coff).b, 0.5);
    }
    if (bloomAmt > 0.01) {
        vec3 hi = fx_straight(cx_blur(uv, bloomRadius)).rgb;
        col += fx_bright(vec4(hi, 1.0), highlightThresh / 100.0, 0.32).rgb * (bloomAmt / 100.0) * 0.75;
    }
    col = cx_sat(col, 1.0 + (saturation / 100.0) * (0.4 + miniatureAmt / 100.0 * 0.6));
    col = (col - 0.18) * (1.0 + contrast / 100.0) + 0.18 + brightness / 100.0 * 0.2;
    col.r *= 1.0 + warmth / 100.0 * 0.14; col.b *= 1.0 - warmth / 100.0 * 0.14;
    col += cx_grain(uv, 1.5, floor(t * 24.0)) * ((noiseAmt + grainAmt) / 100.0) * 0.13;
    vec2 vd = uv - 0.5; vd.x *= aurea.region.z / max(aurea.region.w, 1.0);
    col *= 1.0 - smoothstep(vignetteSize / 200.0, vignetteSize / 100.0, length(vd)) * (vignetteAmt / 100.0);
    vec3 blended = fx_blend(src.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(src.rgb, blended, blendAmt / 100.0), mix(src.a, alpha, blendAmt / 100.0));
}""",
 [("Miniature City",{"focusBand":26,"blurRadius":58,"saturation":58,"miniatureAmt":90,"vignetteAmt":42}),
  ("Subtle Tilt",{"focusBand":46,"blurRadius":26,"saturation":18,"miniatureAmt":40}),
  ("Narrow Band",{"focusBand":13,"blurRadius":72,"bandSoftness":30,"saturation":48}),
  ("Diagonal Band",{"bandAngle":28,"focusBand":30,"blurRadius":55,"saturation":45}),
  ("Hex Bokeh Mini",{"apertureShape":1,"blurRadius":64,"highlightBoost":95,"focusBand":28}),
  ("Top Heavy Blur",{"topBlur":180,"bottomBlur":45,"blurRadius":55,"focusBand":32}),
  ("Bottom Heavy Blur",{"bottomBlur":185,"topBlur":50,"blurRadius":55,"focusBand":32}),
  ("Dreamy Model",{"blurRadius":48,"bloomAmt":70,"brightness":11,"saturation":42,"bandSoftness":75}),
  ("Sharp Band Detail",{"sharpenBand":75,"detailKeep":70,"focusBand":34,"blurRadius":52}),
  ("Drifting Focus",{"focusDrift":85,"driftSpeed":0.8,"blurRadius":56,"focusBand":28}),
  ("Warm Miniature",{"warmth":48,"saturation":52,"vignetteAmt":45,"blurRadius":54}),
  ("Extreme Miniature",{"miniatureAmt":100,"blurRadius":95,"focusBand":18,"saturation":72,"contrast":28}),
  ("Square Bokeh",{"apertureShape":3,"blurRadius":60,"highlightBoost":85,"apertureRotation":18})],
 margin=320)

effect("turbulence", "BCC Turbulence", "BCC Warp",
 "Fractal turbulence displacement with octaves, evolution, swirl and chromatic split for heat haze, smoke and liquid distortion.",
 [F("amount","Amount (px)",42,0,320), F("scale","Scale (px)",150,16,800),
  F("octaves","Octaves",4,1,7), F("evolutionSpeed","Evolution Speed (x)",0.7,0,5),
  F("complexity","Complexity (%)",55,0,100), F("swirlAmt","Swirl Amount (%)",24,0,100),
  P("swirlCenter","Swirl Center",[0.5,0.5]), F("horizontalAmt","Horizontal Amount (%)",100,0,250),
  F("verticalAmt","Vertical Amount (%)",100,0,250), A("direction","Direction (deg)",0),
  F("flowAmt","Flow Amount (%)",30,0,100), F("chromaAmt","Chromatic Fringe (px)",4,0,50),
  F("edgeProtect","Edge Protection (%)",18,0,100), F("lumaInfluence","Luma Influence (%)",22,0,100),
  F("refraction","Refraction (%)",48,0,100), F("highlightAmt","Highlight Amount (%)",18,0,150),
  C("highlightColor","Highlight Color","#cfe8ff"), F("saturation","Saturation (%)",7,-100,120),
  F("contrast","Contrast (%)",7,-60,80), F("sharpenAmt","Sharpen Amount (%)",13,0,100),
  F("detailKeep","Detail Keep (%)",24,0,100), E("blendMode","Blend Mode",BLEND,0),
  F("blendAmt","Blend Amount (%)",100,0,100), F("pulseAmt","Pulse Amount (%)",12,0,100),
  F("pulseSpeed","Pulse Speed (Hz)",1.1,0,7), E("viewMode","View",["Result","Field Only","Height Only"],0),
  F("wrapAmt","Wrap Amount (%)",0,0,100), F("vignetteAmt","Vignette Amount (%)",12,0,100),
  F("noiseContrast","Noise Contrast (%)",30,0,100), B("seamlessLoop","Seamless Loop",False),
  F("loopDuration","Loop Duration (s)",4,0.5,20), F("seedOffset","Seed Offset",6,0,99)],
 r"""
vec2 cx_turb_field(vec2 uv, float t) {
    vec2 px = fx_px(uv);
    float tt = seamlessLoop > 0.5 ? sin(t / max(loopDuration, 0.1) * 6.2831853) * 1.4 : t * evolutionSpeed;
    vec2 p = px / max(scale, 4.0);
    vec2 warp = vec2(fx_fbm(p + vec2(tt * 0.24, seed + seedOffset), int(octaves)),
                     fx_fbm(p + vec2(43.0 - tt * 0.19, seed * 2.0 + seedOffset), int(octaves))) - 0.5;
    float detail = fx_fbm(p * mix(1.0, 3.2, complexity / 100.0) + warp * 2.2 + vec2(-tt * 0.3, tt * 0.21), int(octaves));
    warp += (vec2(detail, fx_fbm(p * 2.1 - warp * 1.8 + seedOffset, int(octaves))) - 0.5) * (complexity / 100.0) * 0.85;
    warp *= 1.0 + noiseContrast / 100.0 * 0.7;
    return warp;
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    float pulse = 1.0 + (pulseAmt / 100.0) * 0.35 * sin(t * pulseSpeed * 6.2831853);
    vec2 field = cx_turb_field(uv, t);
    vec2 off = field * amount * pulse * vec2(horizontalAmt, verticalAmt) / 100.0 * 2.0;
    off = fx_rot(off, direction);
    vec2 flowDir = fx_dir(direction);
    off += flowDir * (flowAmt / 100.0) * amount * 0.35 * sin(t * evolutionSpeed * 1.6 + fx_px(uv).y * 0.01);
    if (swirlAmt > 0.01) {
        vec2 d = uv - swirlCenter;
        float fall = exp(-dot(d, d) * 3.2);
        off += vec2(-d.y, d.x) * aurea.region.w * (swirlAmt / 100.0) * fall * 0.55;
    }
    float protect = 1.0;
    if (edgeProtect > 0.01) protect *= 1.0 - clamp(cx_edge(uv, 2.0) * 2.2, 0.0, 1.0) * edgeProtect / 100.0;
    if (lumaInfluence > 0.01) protect *= 0.45 + fx_luma(src.rgb) * (lumaInfluence / 100.0) * 1.1;
    off *= protect;
    vec2 suv = uv + fx_uv(off * (0.35 + refraction / 100.0));
    if (wrapAmt > 0.01) suv = mix(suv, fract(suv), wrapAmt / 100.0);
    vec4 col = cx_straight(suv);
    if (chromaAmt > 0.01) {
        vec2 coff = fx_uv(normalize(off + vec2(0.001)) * chromaAmt);
        col.r = cx_straight(suv + coff).r;
        col.b = cx_straight(suv - coff).b;
    }
    col.rgb = mix(col.rgb, src.rgb, detailKeep / 100.0 * 0.42);
    if (sharpenAmt > 0.01) {
        vec3 blurC = fx_straight(cx_blur(suv, 2.5)).rgb;
        col.rgb += (col.rgb - blurC) * (sharpenAmt / 100.0);
    }
    float height = clamp(length(field) * 1.9, 0.0, 1.0);
    col.rgb += highlightColor.rgb * pow(height, 3.0) * (highlightAmt / 100.0) * 0.4;
    col.rgb = cx_sat(col.rgb, 1.0 + saturation / 100.0);
    col.rgb = (col.rgb - 0.18) * (1.0 + contrast / 100.0) + 0.18;
    vec2 vd = uv - 0.5;
    col.rgb *= 1.0 - smoothstep(0.34, 0.95, length(vd)) * (vignetteAmt / 100.0);
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) col = vec4(0.5 + field * 1.6, 0.5, 1.0);
    else if (vm == 2) col = vec4(vec3(height), 1.0);
    vec3 blended = fx_blend(src.rgb, max(col.rgb, vec3(0.0)), blendMode);
    return vec4(mix(src.rgb, blended, blendAmt / 100.0), mix(src.a, col.a, blendAmt / 100.0));
}""",
 [("Heat Haze",{"amount":26,"scale":95,"evolutionSpeed":1.6,"verticalAmt":140,"highlightAmt":30}),
  ("Liquid Smoke",{"amount":78,"scale":190,"complexity":80,"swirlAmt":55,"evolutionSpeed":0.55}),
  ("Subtle Wobble",{"amount":15,"scale":170,"evolutionSpeed":0.8,"detailKeep":55}),
  ("Extreme Melt",{"amount":165,"scale":230,"complexity":90,"chromaAmt":18,"octaves":6}),
  ("Swirl Vortex",{"swirlAmt":95,"amount":55,"scale":160,"evolutionSpeed":0.9}),
  ("Horizontal Flow",{"horizontalAmt":190,"verticalAmt":35,"flowAmt":80,"direction":90,"amount":65}),
  ("Vertical Rise",{"verticalAmt":185,"horizontalAmt":40,"flowAmt":75,"direction":0,"amount":60}),
  ("Fine Detail Turbulence",{"scale":62,"octaves":7,"complexity":95,"amount":48}),
  ("Seamless Loop",{"seamlessLoop":True,"loopDuration":3.5,"amount":62,"scale":175}),
  ("Field View",{"viewMode":1,"amount":80,"scale":160}),
  ("Edge Protected",{"edgeProtect":88,"amount":85,"scale":150,"detailKeep":50}),
  ("Pulsing Distortion",{"pulseAmt":85,"pulseSpeed":2.0,"amount":72,"chromaAmt":12}),
  ("Chroma Turbulence",{"chromaAmt":30,"amount":95,"saturation":42,"scale":140})],
 margin=320)

effect("two-strip-color", "BCC Two Strip Color", "BCC Film Style",
 "Two-strip Technicolor: red and cyan-green records only, giving the limited teal-and-salmon palette of 1920s colour film.",
 [F("amount","Amount (%)",82,0,100), F("saturation","Saturation (%)",30,-100,150),
  F("contrast","Contrast (%)",20,-60,100), F("redRecord","Red Record (%)",110,0,200),
  F("cyanRecord","Cyan-Green Record (%)",104,0,200), C("redDye","Red Dye Color","#c8452a"),
  C("cyanDye","Cyan Dye Color","#2a7a72"), F("registration","Registration Offset (px)",2.4,0,40),
  A("registrationAngle","Registration Angle (deg)",18), F("blackDensity","Black Density (%)",34,0,100),
  F("highlightWarmth","Highlight Warmth (%)",34,-100,100), F("shadowCoolness","Shadow Coolness (%)",38,-100,100),
  F("skinProtect","Skin Protection (%)",28,0,100), F("grainAmount","Grain Amount (%)",34,0,100),
  F("grainSize","Grain Size (px)",2.0,0.5,8), F("fadeAmt","Fade Amount (%)",14,0,70),
  F("vignetteAmt","Vignette Amount (%)",32,0,100), F("gateWeave","Gate Weave (px)",3.5,0,30),
  F("flickerAmt","Flicker Amount (%)",12,0,100), F("flickerSpeed","Flicker Speed (Hz)",9,1,30),
  F("halationAmt","Halation Amount (%)",14,0,100), C("halationColor","Halation Color","#ff5a2a"),
  F("bloomAmt","Bloom Amount (%)",12,0,200), E("blendMode","Blend Mode",BLEND,0),
  F("blendAmt","Blend Amount (%)",100,0,100), F("detailKeep","Detail Keep (%)",28,0,100),
  F("softness","Softness (px)",3,0,26), F("paletteShift","Palette Shift (%)",0,-100,100),
  F("gammaPrint","Print Gamma",1.14,0.5,2.2), F("dustAmt","Dust Amount (%)",16,0,100),
  F("scratchAmt","Scratch Amount (%)",12,0,100), F("brightness","Brightness (%)",2,-60,80)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec2 weave = (fx_hash2(vec2(floor(t * 15.0), seed)) - 0.5) * gateWeave;
    vec2 buv = uv + fx_uv(weave);
    vec4 src = cx_straight(buv);
    vec2 reg = fx_uv(fx_dir(registrationAngle) * registration);
    float redRec = cx_straight(buv + reg).r * redRecord / 100.0;
    vec3 cyanSrc = cx_straight(buv - reg).rgb;
    float cyanRec = (cyanSrc.g * 0.62 + cyanSrc.b * 0.38) * cyanRecord / 100.0;
    if (softness > 0.5) {
        vec3 blurC = fx_straight(cx_blur(buv, softness)).rgb;
        redRec = mix(redRec, blurC.r, 0.42);
        cyanRec = mix(cyanRec, blurC.g * 0.62 + blurC.b * 0.38, 0.42);
    }
    redRec = pow(max(redRec, 0.0), gammaPrint);
    cyanRec = pow(max(cyanRec, 0.0), gammaPrint);
    vec3 redDyeC = mix(redDye.rgb, vec3(0.85, 0.35, 0.55), paletteShift / 100.0 * 0.5 + 0.0);
    vec3 cyanDyeC = mix(cyanDye.rgb, vec3(0.2, 0.45, 0.85), paletteShift / 100.0 * 0.5);
    if (paletteShift < 0.0) { redDyeC = mix(redDye.rgb, vec3(0.75, 0.45, 0.2), -paletteShift / 100.0 * 0.6); cyanDyeC = mix(cyanDye.rgb, vec3(0.25, 0.6, 0.4), -paletteShift / 100.0 * 0.6); }
    float luma = clamp(redRec * 0.55 + cyanRec * 0.45, 0.0, 1.4);
    vec3 col = redDyeC * redRec * 1.25 + cyanDyeC * cyanRec * 1.15;
    col = mix(col, vec3(luma), 0.22);
    col = mix(col, col * col * 1.4, blackDensity / 100.0 * (1.0 - smoothstep(0.0, 0.5, luma)));
    col = cx_sat(col, 1.0 + saturation / 100.0);
    col = (col - 0.18) * (1.0 + contrast / 100.0) + 0.18 + brightness / 100.0 * 0.2;
    vec3 srcHsv = fx_rgb2hsv(max(src.rgb, vec3(0.0)));
    float skinW = smoothstep(0.12, 0.02, abs(srcHsv.x - 0.06)) * smoothstep(0.08, 0.3, srcHsv.y);
    col = mix(col, src.rgb * vec3(1.08, 0.92, 0.82), skinW * skinProtect / 100.0);
    float l2 = fx_luma(col);
    col.r *= 1.0 + (highlightWarmth / 100.0) * smoothstep(0.5, 1.0, l2) * 0.24;
    col.b *= 1.0 + (shadowCoolness / 100.0) * (1.0 - smoothstep(0.0, 0.45, l2)) * 0.28;
    col.g *= 1.0 + (shadowCoolness / 100.0) * (1.0 - smoothstep(0.0, 0.45, l2)) * 0.12;
    col = mix(col, col * (1.0 - fadeAmt / 180.0) + fadeAmt / 220.0, fadeAmt / 100.0);
    col = mix(col, src.rgb, detailKeep / 100.0 * 0.36);
    if (bloomAmt > 0.01) {
        vec3 hi = fx_straight(cx_blur(buv, 36.0)).rgb;
        col += fx_bright(vec4(hi, 1.0), 0.5, 0.32).rgb * (bloomAmt / 100.0) * 0.65;
    }
    if (halationAmt > 0.01) {
        vec3 hi = fx_straight(cx_blur(buv, 22.0)).rgb;
        col += halationColor.rgb * smoothstep(0.52, 1.0, fx_luma(hi)) * (halationAmt / 100.0) * 0.5;
    }
    col *= 1.0 + (fx_noise(vec2(t * flickerSpeed, seed)) - 0.5) * (flickerAmt / 100.0) * 0.6;
    col += cx_grain(uv, grainSize, floor(t * 24.0)) * (grainAmount / 100.0) * 0.19;
    if (dustAmt > 0.01) {
        vec2 cell = floor(fx_px(uv) / 4.0);
        float dust = step(1.0 - dustAmt / 100.0 * 0.035, fx_hash(cell + vec2(floor(t * 10.0), seed)));
        col = mix(col, vec3(0.82, 0.78, 0.68), dust * 0.55);
    }
    if (scratchAmt > 0.01) {
        float sx = fx_hash(vec2(seed, floor(t * 2.5))) * aurea.region.z;
        float line = smoothstep(2.0, 0.6, abs(fx_px(uv).x - sx));
        col = mix(col, vec3(0.88, 0.84, 0.76), line * (scratchAmt / 100.0) * 0.75);
    }
    vec2 vd = uv - 0.5; vd.x *= aurea.region.z / max(aurea.region.w, 1.0);
    col *= 1.0 - smoothstep(0.3, 0.95, length(vd)) * (vignetteAmt / 100.0);
    vec3 outCol = mix(src.rgb, max(col, vec3(0.0)), amount / 100.0);
    vec3 blended = fx_blend(src.rgb, outCol, blendMode);
    return vec4(mix(src.rgb, blended, blendAmt / 100.0), src.a);
}""",
 [("1928 Two Strip",{"amount":94,"saturation":42,"grainAmount":48,"vignetteAmt":48,"fadeAmt":22}),
  ("Teal Salmon",{"cyanDye":"#1e7a78","redDye":"#d85a38","saturation":52,"amount":96}),
  ("Faded Archive",{"fadeAmt":44,"grainAmount":68,"dustAmt":45,"scratchAmt":40,"saturation":8}),
  ("Misregistered Print",{"registration":12,"registrationAngle":70,"amount":92}),
  ("Muted Period",{"amount":64,"saturation":6,"contrast":10,"fadeAmt":26}),
  ("Vivid Revival",{"amount":100,"saturation":78,"contrast":34,"bloomAmt":42,"detailKeep":42}),
  ("Cool Shadows",{"shadowCoolness":82,"highlightWarmth":55,"amount":92}),
  ("Palette Shift Pink",{"paletteShift":75,"amount":92,"saturation":45}),
  ("Palette Shift Sepia",{"paletteShift":-75,"amount":90,"fadeAmt":28}),
  ("Skin Friendly",{"skinProtect":85,"amount":88,"saturation":34}),
  ("Subtle Tint",{"amount":36,"saturation":14,"grainAmount":18,"vignetteAmt":16}),
  ("Gate Weave Reel",{"gateWeave":11,"flickerAmt":42,"grainAmount":58,"amount":92}),
  ("Deep Blacks",{"blackDensity":78,"contrast":44,"amount":95,"vignetteAmt":55})],
 margin=160)

effect("unsharp-mask", "BCC Unsharp Mask", "BCC Blur & Sharpen",
 "Unsharp masking with radius, threshold, per-channel amounts, halo suppression and detail enhancement.",
 [F("amount","Amount (%)",85,0,400), F("radius","Radius (px)",14,0.5,160),
  F("threshold","Threshold (%)",8,0,100), F("redAmount","Red Amount (%)",100,0,200),
  F("greenAmount","Green Amount (%)",100,0,200), F("blueAmount","Blue Amount (%)",100,0,200),
  F("alphaAmount","Alpha Amount (%)",60,0,200), E("blurType","Blur Type",["Gaussian","Box","Disc","Bilateral"],0),
  F("haloSuppress","Halo Suppression (%)",34,0,100), F("detailBoost","Detail Boost (%)",26,0,200),
  F("detailRadius","Detail Radius (px)",3.2,0.5,30), F("edgeProtect","Edge Protection (%)",16,0,100),
  F("shadowProtect","Shadow Protection (%)",22,0,100), F("highlightProtect","Highlight Protection (%)",26,0,100),
  F("gammaCorrect","Gamma Correction",1.6,0.4,3), F("saturation","Saturation (%)",4,-100,100),
  F("contrast","Contrast (%)",6,-60,80), F("brightness","Brightness (%)",0,-60,80),
  E("blendMode","Blend Mode",BLEND,0), F("blendAmt","Blend Amount (%)",100,0,100),
  B("viewMask","View Mask",False), F("noiseSuppress","Noise Suppression (%)",28,0,100),
  F("preBlur","Pre Blur (px)",1.2,0,24), F("clarityAmt","Clarity Amount (%)",18,0,150),
  F("clarityRadius","Clarity Radius (px)",46,4,220), F("chromaSharpen","Chroma Sharpen (%)",24,0,150),
  F("lumaSharpen","Luma Sharpen (%)",100,0,200), F("falloff","Falloff (%)",52,0,100),
  F("amountAnim","Amount Animation (%)",0,0,100), F("grainAmt","Grain Amount (%)",0,0,100),
  F("vignetteSharpen","Vignette Sharpen Boost (%)",0,0,200), P("center","Center",[0.5,0.5])],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = preBlur > 0.5 ? fx_straight(cx_blur(uv, preBlur)) : cx_straight(uv);
    vec4 orig = cx_straight(uv);
    vec4 blurred;
    int bt = int(floor(blurType + 0.5));
    if (bt == 3) blurred = fx_straight(cx_smooth(uv, radius, 0.4));
    else blurred = fx_straight(cx_blur(uv, radius));
    vec3 detail = src.rgb - blurred.rgb;
    float detailMag = length(detail);
    float th = threshold / 100.0 * 0.32;
    float mask = smoothstep(th, th + 0.09, detailMag);
    mask *= 1.0 - (noiseSuppress / 100.0) * smoothstep(0.16, 0.0, detailMag);
    float amt = amount / 100.0 * (1.0 + (amountAnim / 100.0) * 0.5 * sin(t * 2.0));
    vec2 vd = uv - center;
    amt *= 1.0 + (vignetteSharpen / 100.0) * smoothstep(0.12, 0.62, length(vd));
    vec3 chanAmt = vec3(redAmount, greenAmount, blueAmount) / 100.0;
    vec3 sharpened = src.rgb + detail * amt * chanAmt * mask * mix(0.6, 1.5, falloff / 100.0);
    if (haloSuppress > 0.01) {
        float over = smoothstep(0.72, 1.05, fx_luma(sharpened));
        float under = smoothstep(0.28, -0.05, fx_luma(sharpened));
        sharpened = mix(sharpened, src.rgb, clamp(over + under, 0.0, 1.0) * haloSuppress / 100.0 * 0.75);
    }
    if (detailBoost > 0.01) {
        vec3 fine = src.rgb - fx_straight(cx_blur(uv, detailRadius)).rgb;
        sharpened += fine * (detailBoost / 100.0) * mask;
    }
    if (clarityAmt > 0.01) {
        vec3 mid = src.rgb - fx_straight(cx_blur(uv, clarityRadius)).rgb;
        sharpened += mid * (clarityAmt / 100.0) * 0.55;
    }
    float lumaDetail = fx_luma(detail);
    sharpened += vec3(lumaDetail) * amt * (lumaSharpen / 100.0 - 1.0) * mask * 0.6;
    vec3 chromaDetail = detail - vec3(lumaDetail);
    sharpened += chromaDetail * (chromaSharpen / 100.0) * mask * 0.7;
    float protect = 0.0;
    if (edgeProtect > 0.01) protect = max(protect, clamp(cx_edge(uv, 2.0) * 2.4, 0.0, 1.0) * edgeProtect / 100.0);
    float luma = fx_luma(src.rgb);
    protect = max(protect, (1.0 - smoothstep(0.02, 0.32, luma)) * shadowProtect / 100.0);
    protect = max(protect, smoothstep(0.72, 1.0, luma) * highlightProtect / 100.0);
    vec3 col = mix(sharpened, src.rgb, clamp(protect, 0.0, 1.0) * 0.8);
    float alpha = clamp(src.a + (src.a - blurred.a) * amt * (alphaAmount / 100.0) * mask, 0.0, 1.0);
    col = cx_sat(col, 1.0 + saturation / 100.0);
    col = (col - 0.18) * (1.0 + contrast / 100.0) + 0.18 + brightness / 100.0 * 0.2;
    col = pow(max(col, vec3(0.0)), vec3(1.0 / max(gammaCorrect, 0.1)) * 0.22 + 0.78);
    col += cx_grain(uv, 1.5, floor(t * 24.0)) * (grainAmt / 100.0) * 0.14;
    if (viewMask > 0.5) col = vec3(mask);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, alpha, blendAmt / 100.0));
}""",
 [("Classic Sharpen",{"amount":110,"radius":12,"threshold":6,"detailBoost":35}),
  ("Subtle Polish",{"amount":42,"radius":8,"threshold":14,"noiseSuppress":55,"haloSuppress":60}),
  ("Clarity Punch",{"clarityAmt":95,"clarityRadius":70,"amount":80,"contrast":16}),
  ("Fine Detail",{"detailBoost":120,"detailRadius":2.2,"amount":70,"radius":7}),
  ("Wide Radius",{"amount":95,"radius":65,"threshold":4,"clarityAmt":45}),
  ("Halo Free",{"haloSuppress":92,"amount":150,"radius":18,"highlightProtect":70,"shadowProtect":65}),
  ("Aggressive",{"amount":260,"radius":16,"threshold":2,"detailBoost":80,"saturation":18}),
  ("Bilateral Edge Safe",{"blurType":3,"amount":130,"radius":20,"edgeProtect":65}),
  ("Luma Only",{"lumaSharpen":190,"chromaSharpen":0,"amount":105,"radius":13}),
  ("Chroma Crisp",{"chromaSharpen":130,"lumaSharpen":70,"amount":95,"saturation":22}),
  ("Mask View",{"viewMask":True,"amount":120,"radius":15}),
  ("Vignette Sharp",{"vignetteSharpen":150,"amount":75,"radius":14}),
  ("Noise Safe",{"noiseSuppress":90,"threshold":26,"amount":95,"preBlur":2.6})],
 margin=192)

effect("vignette", "BCC Vignette", "BCC Film Style",
 "Photographic vignette with shape, feather, colour tint, highlight protection and optional inverse brightening.",
 [F("amount","Amount (%)",58,-100,100), F("size","Size (%)",72,10,180),
  F("feather","Feather (%)",62,0,100), P("center","Center",[0.5,0.5]),
  E("shape","Shape",["Elliptical","Rectangular","Circular","Diamond"],0),
  F("aspect","Aspect Ratio",1.25,0.4,3), A("rotation","Rotation (deg)",0),
  F("cornerRadius","Corner Radius (px)",90,0,500), C("vignetteColor","Vignette Color","#000000"),
  F("colorizeAmt","Colorize Amount (%)",18,0,100), F("highlightProtect","Highlight Protection (%)",30,0,100),
  F("shadowBoost","Shadow Boost (%)",16,0,100), F("saturationShift","Saturation Shift (%)",-14,-100,100),
  F("warmthShift","Warmth Shift (%)",8,-100,100), F("blurAmt","Edge Blur (px)",6,0,90),
  F("grainAmt","Grain Amount (%)",12,0,100), F("grainSize","Grain Size (px)",1.8,0.5,8),
  F("brightness","Brightness (%)",0,-60,80), F("contrast","Contrast (%)",8,-60,80),
  F("saturation","Saturation (%)",2,-100,100), E("blendMode","Blend Mode",BLEND,0),
  F("blendAmt","Blend Amount (%)",100,0,100), F("pulseAmt","Pulse Amount (%)",0,0,100),
  F("pulseSpeed","Pulse Speed (Hz)",0.8,0,6), F("centerShiftX","Center Shift X (px)",0,-400,400),
  F("centerShiftY","Center Shift Y (px)",0,-400,400), F("falloffPower","Falloff Power",1.5,0.3,4),
  B("invert","Invert (Brighten Edges)",False), F("detailKeep","Detail Keep (%)",45,0,100),
  F("diffusion","Diffusion (%)",6,0,100), F("halationAmt","Halation Amount (%)",8,0,100),
  C("halationColor","Halation Color","#ff5a2a")],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    vec3 base = src.rgb;
    if (diffusion > 0.01) base = mix(base, fx_straight(cx_blur(uv, 8.0)).rgb, diffusion / 100.0 * 0.55);
    base = mix(base, src.rgb, detailKeep / 100.0 * 0.4);
    vec2 ctr = center + fx_uv(vec2(centerShiftX, centerShiftY));
    vec2 d = uv - ctr;
    d.x *= aurea.region.z / max(aurea.region.w, 1.0);
    d = fx_rot(d, -rotation);
    d.x /= max(aspect, 0.05);
    float pulse = 1.0 + (pulseAmt / 100.0) * 0.16 * sin(t * pulseSpeed * 6.2831853);
    float dist;
    int sh = int(floor(shape + 0.5));
    if (sh == 1) {
        vec2 q = abs(fx_px(uv - ctr)) - aurea.region.zw * 0.5 * (size / 100.0) + cornerRadius;
        dist = (length(max(q, vec2(0.0))) + min(max(q.x, q.y), 0.0) - cornerRadius) / max(aurea.region.w, 1.0) + 0.5;
    } else if (sh == 2) dist = length(d) * 1.65;
    else if (sh == 3) dist = (abs(d.x) + abs(d.y)) * 1.25;
    else dist = length(d) * 1.55;
    dist /= max(size / 100.0, 0.05) * pulse;
    if (blurAmt > 0.5) dist = mix(dist, fx_luma(fx_straight(cx_blur(uv, blurAmt)).rgb) * 0.4 + dist * 0.6, 0.35);
    float featherW = mix(0.08, 0.95, feather / 100.0);
    float vig = smoothstep(1.0 - featherW, 1.0 + featherW * 0.35, dist);
    vig = pow(clamp(vig, 0.0, 1.0), falloffPower);
    float amt = amount / 100.0 * (invert > 0.5 ? -1.0 : 1.0);
    float luma = fx_luma(base);
    float protect = smoothstep(0.55, 1.0, luma) * highlightProtect / 100.0;
    float effectAmt = vig * amt * (1.0 - protect * 0.8);
    vec3 col = base * (1.0 - effectAmt);
    col = mix(col, vignetteColor.rgb * (0.25 + luma * 0.6), clamp(effectAmt, 0.0, 1.0) * (colorizeAmt / 100.0));
    col *= 1.0 - (shadowBoost / 100.0) * vig * (1.0 - smoothstep(0.0, 0.45, luma)) * 0.5;
    col = cx_sat(col, 1.0 + (saturation / 100.0) + (saturationShift / 100.0) * vig);
    col.r *= 1.0 + (warmthShift / 100.0) * vig * 0.18;
    col.b *= 1.0 - (warmthShift / 100.0) * vig * 0.18;
    col = (col - 0.18) * (1.0 + contrast / 100.0) + 0.18 + brightness / 100.0 * 0.2;
    if (halationAmt > 0.01) {
        vec3 hi = fx_straight(cx_blur(uv, 24.0)).rgb;
        col += halationColor.rgb * smoothstep(0.52, 1.0, fx_luma(hi)) * (halationAmt / 100.0) * 0.45;
    }
    col += cx_grain(uv, grainSize, floor(t * 24.0)) * (grainAmt / 100.0) * (0.35 + vig) * 0.16;
    vec3 blended = fx_blend(src.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(src.rgb, blended, blendAmt / 100.0), src.a);
}""",
 [("Classic Vignette",{"amount":72,"size":68,"feather":70,"contrast":14}),
  ("Subtle Frame",{"amount":32,"size":88,"feather":85}),
  ("Heavy Tunnel",{"amount":92,"size":52,"feather":48,"falloffPower":2.2,"grainAmt":30}),
  ("Rectangular Frame",{"shape":1,"amount":78,"size":82,"cornerRadius":60,"feather":55}),
  ("Circular Spotlight",{"shape":2,"amount":85,"size":62,"feather":65,"highlightProtect":60}),
  ("Diamond Vignette",{"shape":3,"amount":75,"size":78,"rotation":12}),
  ("Warm Edges",{"vignetteColor":"#3a1c08","colorizeAmt":65,"warmthShift":55,"amount":70}),
  ("Cool Edges",{"vignetteColor":"#0c1c34","colorizeAmt":62,"warmthShift":-50,"amount":72}),
  ("Brighten Edges",{"invert":True,"amount":55,"size":75,"feather":80}),
  ("Pulsing Vignette",{"pulseAmt":80,"pulseSpeed":1.4,"amount":80,"size":66}),
  ("Oval Portrait",{"aspect":0.72,"amount":82,"size":70,"feather":72,"highlightProtect":55}),
  ("Wide Cinematic",{"aspect":2.1,"amount":76,"size":80,"feather":68,"contrast":18}),
  ("Grainy Film Frame",{"grainAmt":62,"amount":84,"size":64,"saturationShift":-45,"halationAmt":35})],
 margin=96)

effect("watercolor", "BCC Water Color", "BCC Art Looks",
 "Watercolor wash: pigment pooling at edges, paper texture, colour bleeding and soft tonal regions with ink outlines.",
 [F("soften","Soften (px)",16,0,64), F("softenIterations","Soften Iterations",3,1,6),
  F("rangeSigma","Soften Range (%)",34,2,100), F("pigmentAmt","Pigment Amount (%)",62,0,100),
  F("edgeDarken","Edge Darkening (%)",48,0,100), F("edgeWidth","Edge Width (px)",3.2,0.5,14),
  C("edgeColor","Edge Color","#2a2118"), F("paperTexture","Paper Texture (%)",46,0,100),
  F("paperScale","Paper Scale (px)",4.2,1,28), C("paperColor","Paper Color","#f6efe0"),
  F("paperAmt","Paper Amount (%)",38,0,100), F("bleedAmt","Color Bleed (px)",9,0,60),
  F("saturation","Saturation (%)",22,-100,140), F("brightness","Brightness (%)",7,-60,80),
  F("contrast","Contrast (%)",10,-60,80), F("washLevels","Wash Levels",7,2,24),
  F("washSoftness","Wash Softness (%)",42,0,100), F("granulation","Granulation (%)",38,0,100),
  F("granulationScale","Granulation Scale (px)",16,3,90), F("bloomAmt","Bloom Amount (%)",20,0,100),
  F("bloomScale","Bloom Scale (px)",90,16,420), F("detailKeep","Detail Keep (%)",18,0,100),
  F("lineThreshold","Line Threshold (%)",30,0,100), F("lineOpacity","Line Opacity (%)",42,0,100),
  E("applyMode","Apply Mode",BLEND,0), F("applyMix","Apply Mix (%)",100,0,100),
  F("boilAmt","Wash Boil Amount (px)",0,0,6), F("boilSpeed","Boil Speed (fps)",7,1,24),
  F("shadowTintAmt","Shadow Tint Amount (%)",16,0,100), C("shadowTint","Shadow Tint","#34486a"),
  F("highlightTintAmt","Highlight Tint Amount (%)",12,0,100), C("highlightTint","Highlight Tint","#fff0d0"),
  E("viewMode","View",["Result","Edges Only","Wash Only"],0), F("dryBrushAmt","Dry Brush Amount (%)",18,0,100)],
 r"""
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec2 boil = boilAmt > 0.01 ? fx_uv((fx_hash2(vec2(floor(t * boilSpeed), seed)) - 0.5) * boilAmt * 2.0) : vec2(0.0);
    vec2 suv = uv + boil;
    vec4 src = cx_straight(suv);
    vec4 wash = src;
    int iters = int(floor(softenIterations + 0.5));
    for (int i = 0; i < 6; ++i) {
        if (i >= iters) break;
        wash = fx_straight(cx_smooth(suv, soften, rangeSigma / 100.0 * 0.85 + 0.04));
    }
    vec3 col = wash.rgb;
    if (bleedAmt > 0.5) {
        vec3 bleed = fx_straight(cx_blur(suv, bleedAmt)).rgb;
        col = mix(col, bleed, 0.42);
    }
    col = mix(col, src.rgb, detailKeep / 100.0 * 0.5);
    float lv = max(washLevels, 2.0);
    vec3 post = cx_posterize(clamp(col, 0.0, 1.0), lv);
    col = mix(post, col, washSoftness / 100.0 * 0.72);
    col = cx_sat(col, 1.0 + saturation / 100.0);
    col = (col - 0.18) * (1.0 + contrast / 100.0) + 0.18 + brightness / 100.0 * 0.22;
    float luma = fx_luma(col);
    col = mix(col, shadowTint.rgb * (0.3 + luma), shadowTintAmt / 100.0 * (1.0 - smoothstep(0.05, 0.5, luma)));
    col = mix(col, highlightTint.rgb * max(luma, 0.42), highlightTintAmt / 100.0 * smoothstep(0.55, 1.0, luma));
    // Pigment pooling: darken where local gradient is high (edges of washes).
    float edge = cx_edge(suv, edgeWidth);
    float pool = smoothstep(0.06, 0.5, edge);
    col *= 1.0 - pool * (pigmentAmt / 100.0) * 0.42;
    col = mix(col, col * edgeColor.rgb * 2.2, pool * (edgeDarken / 100.0) * 0.55);
    float line = smoothstep(lineThreshold / 100.0 * 0.5, lineThreshold / 100.0 * 0.5 + 0.2, edge);
    col = mix(col, edgeColor.rgb, line * (lineOpacity / 100.0));
    float gran = fx_fbm(fx_px(uv) / max(granulationScale, 1.0) + seed * 3.7, 4);
    col *= 1.0 - (gran - 0.5) * (granulation / 100.0) * 0.55 * (1.0 - luma * 0.6);
    float bloom = fx_fbm(fx_px(uv) / max(bloomScale, 4.0) + seed * 6.1, 3);
    float bloomMask = smoothstep(0.58, 0.85, bloom) * (bloomAmt / 100.0);
    col = mix(col, paperColor.rgb, bloomMask * 0.55);
    float paper = fx_fbm(fx_px(uv) / max(paperScale, 0.5), 4);
    col = mix(col, paperColor.rgb * (0.35 + luma * 0.95), paperAmt / 100.0 * smoothstep(0.55, 1.0, luma) * 0.75);
    col *= 1.0 + (paper - 0.5) * (paperTexture / 100.0) * 0.42;
    if (dryBrushAmt > 0.01) {
        float dry = smoothstep(0.62, 0.9, fx_noise(fx_px(uv) / vec2(46.0, 3.0) + seed));
        col = mix(col, paperColor.rgb, dry * (dryBrushAmt / 100.0) * smoothstep(0.45, 0.9, luma) * 0.6);
    }
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) col = mix(paperColor.rgb, edgeColor.rgb, clamp(pool + line, 0.0, 1.0));
    else if (vm == 2) col = wash.rgb;
    vec3 blended = fx_blend(src.rgb, max(col, vec3(0.0)), applyMode);
    return vec4(mix(src.rgb, blended, applyMix / 100.0), wash.a);
}""",
 [("Classic Watercolor",{"soften":20,"pigmentAmt":75,"paperTexture":60,"saturation":34}),
  ("Loose Wash",{"soften":30,"bleedAmt":22,"washLevels":5,"detailKeep":6,"edgeDarken":30}),
  ("Tight Illustration",{"soften":10,"detailKeep":48,"lineOpacity":72,"lineThreshold":22,"paperTexture":32}),
  ("Granulated Pigment",{"granulation":85,"granulationScale":11,"pigmentAmt":80,"paperTexture":65}),
  ("Blooming Washes",{"bloomAmt":75,"bloomScale":65,"soften":24,"bleedAmt":16}),
  ("Dry Brush",{"dryBrushAmt":80,"paperTexture":70,"soften":14,"detailKeep":35}),
  ("Muted Palette",{"saturation":-32,"brightness":10,"shadowTintAmt":38,"paperAmt":55}),
  ("Vivid Pigment",{"saturation":68,"contrast":24,"pigmentAmt":85,"edgeDarken":62}),
  ("Sepia Wash",{"shadowTint":"#5a3a1c","highlightTint":"#f2ddae","saturation":-28,"paperColor":"#f0e0bc"}),
  ("Cool Wash",{"shadowTint":"#1e3a6a","highlightTint":"#dceeff","saturation":18}),
  ("Boiling Wash",{"boilAmt":3.2,"boilSpeed":8,"paperTexture":55,"soften":20}),
  ("Edges Only",{"viewMode":1,"edgeWidth":4.2,"pigmentAmt":85}),
  ("Poster Wash",{"washLevels":4,"washSoftness":12,"soften":26,"saturation":48})],
 margin=128)

effect("wave", "BCC Wave", "BCC Warp",
 "Sinusoidal wave displacement along a direction with amplitude, wavelength, phase animation and refraction shading.",
 [F("amplitude","Amplitude (px)",30,0,280), F("wavelength","Wavelength (px)",130,12,700),
  A("waveAngle","Wave Angle (deg)",90), F("phase","Phase (deg)",0,-360,360),
  F("waveSpeed","Wave Speed (x)",1.0,0,6), E("waveShape","Wave Shape",["Sine","Sharp Crest","Sawtooth","Square Soft","Triangle"],0),
  F("secondWaveAmt","Second Wave Amount (%)",28,0,100), F("secondWavelength","Second Wavelength (px)",64,8,420),
  A("secondAngle","Second Wave Angle (deg)",18), F("decay","Decay (%)",16,0,100),
  P("center","Center",[0.5,0.5]), F("radius","Radius (%)",110,15,260),
  F("refraction","Refraction (%)",52,0,100), F("highlightAmt","Highlight Amount (%)",28,0,170),
  C("highlightColor","Highlight Color","#cfe8ff"), F("shadowAmt","Shadow Amount (%)",22,0,100),
  F("chromaAmt","Chromatic Fringe (px)",4,0,50), F("noiseWarp","Noise Warp (px)",8,0,130),
  F("noiseScale","Noise Scale (px)",130,20,600), F("saturation","Saturation (%)",7,-100,120),
  F("contrast","Contrast (%)",7,-60,80), F("sharpenAmt","Sharpen Amount (%)",13,0,100),
  F("detailKeep","Detail Keep (%)",26,0,100), E("blendMode","Blend Mode",BLEND,0),
  F("blendAmt","Blend Amount (%)",100,0,100), F("pulseAmt","Pulse Amount (%)",10,0,100),
  F("pulseSpeed","Pulse Speed (Hz)",1.0,0,7), F("edgeSoftness","Edge Softness (%)",36,0,100),
  C("outsideColor","Outside Color","#000000"), F("outsideOpacity","Outside Opacity (%)",100,0,100),
  F("vignetteAmt","Vignette Amount (%)",14,0,100), F("aspect","Aspect Ratio",1,0.4,2.5)],
 r"""
float cx_wave_shape(float ph) {
    int ws = int(floor(waveShape + 0.5));
    if (ws == 1) return pow(0.5 + 0.5 * sin(ph), 2.6) * 2.0 - 1.0;
    if (ws == 2) return fract(ph / 6.2831853) * 2.0 - 1.0;
    if (ws == 3) return tanh(sin(ph) * 2.4);
    if (ws == 4) return asin(sin(ph)) / 1.5707963;
    return sin(ph);
}
vec4 cx_core(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    vec2 px = fx_px(uv);
    vec2 ctr = fx_px(center);
    vec2 rel = px - ctr;
    rel.x /= max(aspect, 0.05);
    float rNorm = length(rel) / max(aurea.region.w * 0.5 * radius / 100.0, 1.0);
    float fall = exp(-rNorm * mix(0.08, 2.2, decay / 100.0)) * smoothstep(1.5, 1.5 - edgeSoftness / 100.0 * 0.7, rNorm);
    float pulse = 1.0 + (pulseAmt / 100.0) * 0.35 * sin(t * pulseSpeed * 6.2831853);
    vec2 dir = fx_dir(waveAngle);
    vec2 perp = vec2(-dir.y, dir.x);
    float phase1 = dot(rel, perp) / max(wavelength, 2.0) * 6.2831853 + radians(phase) - t * waveSpeed * 4.2;
    float h1 = cx_wave_shape(phase1);
    vec2 off = dir * h1 * amplitude * fall * pulse;
    float height = h1 * fall;
    if (secondWaveAmt > 0.01) {
        vec2 dir2 = fx_dir(secondAngle);
        vec2 perp2 = vec2(-dir2.y, dir2.x);
        float phase2 = dot(rel, perp2) / max(secondWavelength, 2.0) * 6.2831853 - t * waveSpeed * 3.1 + 1.7;
        float h2 = cx_wave_shape(phase2);
        off += dir2 * h2 * amplitude * (secondWaveAmt / 100.0) * fall;
        height += h2 * (secondWaveAmt / 100.0) * fall;
    }
    if (noiseWarp > 0.01) {
        vec2 nOff = vec2(fx_fbm(px / max(noiseScale, 5.0) + vec2(t * 0.15, seed), 3),
                         fx_fbm(px / max(noiseScale, 5.0) + vec2(39.0 - t * 0.11, seed), 3)) - 0.5;
        off += nOff * noiseWarp * fall;
    }
    vec2 suv = uv + fx_uv(off * (0.35 + refraction / 100.0));
    vec4 col = cx_straight(suv);
    if (chromaAmt > 0.01) {
        vec2 coff = fx_uv(dir * chromaAmt * abs(height));
        col.r = cx_straight(suv + coff).r;
        col.b = cx_straight(suv - coff).b;
    }
    col.rgb = mix(col.rgb, src.rgb, detailKeep / 100.0 * 0.4);
    if (sharpenAmt > 0.01) {
        vec3 blurC = fx_straight(cx_blur(suv, 2.5)).rgb;
        col.rgb += (col.rgb - blurC) * (sharpenAmt / 100.0);
    }
    float crest = smoothstep(0.35, 0.95, height);
    float trough = smoothstep(-0.35, -0.95, height);
    col.rgb += highlightColor.rgb * crest * (highlightAmt / 100.0) * 0.4;
    col.rgb *= 1.0 - trough * (shadowAmt / 100.0) * 0.52;
    col.rgb = cx_sat(col.rgb, 1.0 + saturation / 100.0);
    col.rgb = (col.rgb - 0.18) * (1.0 + contrast / 100.0) + 0.18;
    float disc = smoothstep(1.55, 1.55 - edgeSoftness / 100.0 * 0.7, rNorm);
    col.rgb *= 1.0 - smoothstep(0.5, 1.5, rNorm) * (vignetteAmt / 100.0);
    col.rgb = mix(outsideColor.rgb, col.rgb, disc);
    float alpha = mix(outsideOpacity / 100.0, col.a, disc);
    vec3 blended = fx_blend(src.rgb, max(col.rgb, vec3(0.0)), blendMode);
    return vec4(mix(src.rgb, blended, blendAmt / 100.0), mix(src.a, alpha, blendAmt / 100.0));
}""",
 [("Ocean Wave",{"amplitude":42,"wavelength":150,"waveSpeed":1.3,"highlightAmt":55,"secondWaveAmt":45}),
  ("Gentle Undulation",{"amplitude":15,"wavelength":210,"waveSpeed":0.7,"detailKeep":55}),
  ("Flag Wave",{"waveAngle":90,"amplitude":38,"wavelength":180,"secondWaveAmt":18,"shadowAmt":42}),
  ("Vertical Waves",{"waveAngle":0,"amplitude":40,"wavelength":140,"highlightAmt":45}),
  ("Diagonal Flow",{"waveAngle":45,"secondAngle":-30,"secondWaveAmt":65,"amplitude":48}),
  ("Sharp Crests",{"waveShape":1,"amplitude":55,"highlightAmt":85,"shadowAmt":55}),
  ("Sawtooth Warp",{"waveShape":2,"amplitude":46,"wavelength":96}),
  ("Square Soft Wave",{"waveShape":3,"amplitude":48,"wavelength":165}),
  ("Triangle Wave",{"waveShape":4,"amplitude":44,"wavelength":135}),
  ("Extreme Distortion",{"amplitude":135,"wavelength":84,"refraction":95,"chromaAmt":20,"secondWaveAmt":70}),
  ("Localized Ripple Wave",{"radius":62,"decay":72,"amplitude":52,"edgeSoftness":65}),
  ("Pulsing Waves",{"pulseAmt":88,"pulseSpeed":1.9,"amplitude":58,"highlightAmt":70}),
  ("Noise Ocean",{"noiseWarp":65,"noiseScale":95,"amplitude":38,"secondWaveAmt":55})],
 margin=256)

if __name__ == "__main__":
    main()
