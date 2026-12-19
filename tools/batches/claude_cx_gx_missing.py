#!/usr/bin/env python3
"""Generator: Continuum + Red Giant effects Claude omitted (30+30).
Independent counterparts; research in docs/research/claude_cx_gx_missing.md.
Writes claude-src/cx_missing/<slug> and claude-src/gx_missing/<slug>.
"""
import copy, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gx_v3_ext import ext_params, EXT_GLSL

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = None
SHARED = open(os.path.join(ROOT, "tools", "shared.glsl")).read().rstrip() + "\n\n"
BLEND = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
         "Hard Light", "Darken", "Lighten", "Difference", "Exclusion", "Subtract"]

def F(i, label, d, lo, hi): return {"id": i, "type": "float", "label": label, "default": d, "min": lo, "max": hi}
def I(i, label, d, lo, hi): return {"id": i, "type": "int", "label": label, "default": d, "min": lo, "max": hi}
def B(i, label, d=False): return {"id": i, "type": "bool", "label": label, "default": d}
def E(i, label, options, d=0): return {"id": i, "type": "enum", "label": label, "options": options, "default": d}
def C(i, label, d): return {"id": i, "type": "color", "label": label, "default": d}
def Pt(i, label, d): return {"id": i, "type": "point", "label": label, "default": d}
def A(i, label, d=0): return {"id": i, "type": "angle", "label": label, "default": d, "min": -360, "max": 360}
def L(i, label): return {"id": i, "type": "layerImage", "label": label}

# Detail section (applied after core in pass 1) — labelled Finish: in UI order
# it sits between core and grade; defaults neutral.
DETAIL = [
    F("detailAmount", "Finish: Detail Amount", 0.0, -2, 2),
    F("detailRadius", "Finish: Detail Radius (px)", 6, 0.5, 60),
    F("detailSmooth", "Finish: Smooth Amount", 0.0, 0, 1),
    F("detailEdge", "Finish: Edge Boost", 0.0, 0, 2),
    F("detailSat", "Finish: Saturation", 1.0, 0, 3),
    A("detailHue", "Finish: Hue Shift (deg)", 0),
    F("detailGamma", "Finish: Gamma", 1.0, 0.2, 3),
    F("detailBlack", "Finish: Black Point", 0.0, -0.5, 0.5),
    F("detailWhite", "Finish: White Point", 1.0, 0.5, 2),
    F("detailAlpha", "Finish: Alpha Scale", 1.0, 0, 2),
]
FINISH = [
    F("finBright", "Finish: Brightness", 1.0, 0, 3),
    F("finContrast", "Finish: Contrast", 1.0, 0, 3),
    F("finSat", "Finish: Saturation 2", 1.0, 0, 3),
    A("finHue", "Finish: Hue Shift 2 (deg)", 0),
    F("finGamma", "Finish: Gamma 2", 1.0, 0.2, 3),
    F("finGlow", "Finish: Glow Amount", 0.0, 0, 3),
    F("finGlowWidth", "Finish: Glow Width (px)", 24, 0, 200),
    F("finGrain", "Finish: Grain Amount", 0.0, 0, 1),
    F("finGrainSize", "Finish: Grain Size (px)", 1.5, 0.5, 8),
    F("finVig", "Finish: Vignette Amount", 0.0, 0, 1),
    F("finVigSoft", "Finish: Vignette Softness", 0.6, 0.05, 1.5),
    F("finTemp", "Finish: Temperature", 0.0, -1, 1),
    F("mixSource", "Mix With Source", 0.0, 0, 1),
    E("blendMode", "Blend With Source", BLEND, 0),
    F("opacity", "Opacity", 1.0, 0, 1),
]

HELPERS = r"""
float sx_lum(vec3 q_c) { return fx_luma(q_c); }
vec4 sx_srcS(vec2 q_uv) { return fx_straight(fx_src(q_uv)); }
float sx_edge(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(q_px));
    float q_c = sx_lum(sx_srcS(q_uv).rgb);
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb) - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb) - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return length(vec2(q_x, q_y)) + abs(q_c) * 0.0;
}
vec2 sx_grad(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(q_px));
    float q_x = sx_lum(sx_srcS(q_uv + vec2(q_o.x, 0.0)).rgb) - sx_lum(sx_srcS(q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_y = sx_lum(sx_srcS(q_uv + vec2(0.0, q_o.y)).rgb) - sx_lum(sx_srcS(q_uv - vec2(0.0, q_o.y)).rgb);
    return vec2(q_x, q_y);
}
vec3 sx_hsvAdj(vec3 q_c, float q_hue, float q_sat) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_hue / 6.2831853);
    q_h.y = clamp(q_h.y * q_sat, 0.0, 1.0);
    return fx_hsv2rgb(q_h);
}
float sx_thresh(float q_l, float q_t, float q_soft) {
    return smoothstep(q_t, q_t + max(q_soft, 0.001), q_l);
}
vec4 sx_brightSrc(vec2 q_uv, float q_t, float q_soft) {
    vec4 q_c = fx_src(q_uv);
    return q_c * sx_thresh(sx_lum(q_c.rgb), q_t, q_soft);
}
float sx_rand(float q_seed, float q_jitter) {
    float q_f = floor(aurea.time.y / max(q_jitter, 1.0));
    return q_seed * 17.31 + q_f * 7.77;
}
vec3 sx_tone(vec3 q_c, float q_black, float q_white, float q_gamma) {
    vec3 q_v = clamp((q_c - q_black) / max(q_white - q_black, 0.001), 0.0, 4.0);
    return pow(q_v, vec3(1.0 / max(q_gamma, 0.05)));
}
"""

DETAIL_GLSL = r"""
vec4 sx_detail(vec4 q_in, vec2 q_uv) {
    vec4 q_c = fx_straight(q_in);
    if (detailSmooth > 0.001) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, detailRadius, 24));
        q_c.rgb = mix(q_c.rgb, q_b.rgb, detailSmooth * 0.8);
    }
    if (abs(detailAmount) > 0.001 || detailEdge > 0.001) {
        vec4 q_b = fx_straight(fx_blur_src(q_uv, detailRadius, 24));
        q_c.rgb += (q_c.rgb - q_b.rgb) * detailAmount;
        q_c.rgb += vec3(sx_edge(q_uv, 2.0)) * detailEdge * 0.25;
    }
    q_c.rgb = sx_hsvAdj(q_c.rgb, detailHue, detailSat);
    q_c.rgb = sx_tone(q_c.rgb, detailBlack, detailWhite, detailGamma);
    q_c.a = clamp(q_c.a * detailAlpha, 0.0, 1.0);
    return fx_out(q_c);
}
"""

PASS2 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = textureLod(fxa, uv, 0.0);
    return fx_bright(q_c, 0.55, 0.35);
}
"""

PASS3 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_core = textureLod(fxa, uv, 0.0);
    vec4 q_c = fx_straight(q_core);
    vec4 q_src = fx_straight(fx_src(uv));
    if (finGlow > 0.001) {
        vec4 q_g = fx_straight(fx_blur_tex(fxb, uv, finGlowWidth, 32));
        q_c.rgb += q_g.rgb * finGlow;
        q_c.a = clamp(q_c.a + q_g.a * finGlow * 0.5, 0.0, 1.0);
    }
    q_c.rgb *= finBright;
    q_c.rgb = (q_c.rgb - 0.5) * finContrast + 0.5;
    q_c.rgb = sx_hsvAdj(max(q_c.rgb, vec3(0.0)), finHue, finSat);
    q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    q_c.rgb *= vec3(1.0 + finTemp * 0.18, 1.0, 1.0 - finTemp * 0.18);
    if (finGrain > 0.001) {
        vec2 q_gp = floor(fx_px(uv) / max(finGrainSize, 0.5));
        float q_n = fx_hash(q_gp + floor(aurea.time.y) * 13.7) - 0.5;
        q_c.rgb += q_n * finGrain * 0.35;
    }
    if (finVig > 0.001) {
        float q_d = length((uv - 0.5) * vec2(1.15, 1.0)) * 1.4142;
        q_c.rgb *= 1.0 - finVig * smoothstep(1.0 - finVigSoft, 1.05, q_d);
    }
    GXV3HOOK
    vec3 q_blended = fx_blend(q_src.rgb, max(q_c.rgb, vec3(0.0)), blendMode);
    q_c.rgb = mix(q_blended, q_src.rgb, mixSource);
    q_c.a = clamp(mix(q_c.a, q_src.a, mixSource) * opacity, 0.0, 1.0);
    return fx_out(q_c);
}
"""

PLUGINS=[]
PRESET_NAMES=["Soft","Strong","Warm","Cool","Vintage","Neon","Mono","Dreamy","Punchy","Subtle","Extreme","Night","Studio"]
PALETTE=["#FFB37A","#7AC7FF","#FF7AD9","#8CFFB0","#FFE27A","#B07AFF","#7AFFE0","#FF8C7A","#A0C8FF","#F2F2F2","#FFD24A","#6AE0FF","#FF6A8C"]
def make_presets(params):
    core=[p for p in params if not p["id"].startswith(("detail","fin","mix","blend","opacity"))]
    out=[]; factors=[0.55,1.7,1.15,0.85,0.7,2.1,0.9,0.45,1.45,0.35,2.6,0.65,1.25]
    for k,name in enumerate(PRESET_NAMES):
        s={}; f=factors[k]
        for j,p in enumerate(core):
            if p["type"]=="float" and j%2==(k%2):
                v=p["default"]*(f if j%4!=3 else 2.0-f*0.5)
                if abs(p["default"])<0.01: v=p["default"]+(f-1.0)*(p["max"]-p["min"])*0.12
                s[p["id"]]=round(max(p["min"],min(p["max"],v)),4)
            elif p["type"]=="color" and k in (2,3,5,7,10): s[p["id"]]=PALETTE[(k+j)%len(PALETTE)]
            elif p["type"]=="bool" and j%5==k%5: s[p["id"]]=not p["default"]
            elif p["type"]=="enum" and j%3==k%3: s[p["id"]]=(p["default"]+1+k)%len(p["options"])
            elif p["type"]=="int" and j%2==0: s[p["id"]]=int(max(p["min"],min(p["max"],round(p["default"]*f))))
        s["finSat"]=[0.9,1.25,1.15,0.85,0.7,1.6,0.0,0.95,1.4,0.95,1.8,0.8,1.05][k]
        s["finTemp"]=[0,0.1,0.55,-0.55,0.35,0.2,0,-0.15,0.15,0,0.3,-0.4,0][k]
        s["finGlow"]=[0.25,0.6,0.3,0.3,0.15,0.9,0.2,0.8,0.4,0.05,1.2,0.5,0.2][k]
        s["finGrain"]=[0.05,0.1,0.12,0.08,0.45,0.05,0.2,0.1,0.05,0.02,0.3,0.25,0.03][k]
        s["finVig"]=[0.15,0.3,0.35,0.3,0.55,0.2,0.4,0.45,0.25,0.05,0.6,0.65,0.1][k]
        out.append({"id":name.lower(),"name":name,"set":s})
    return out

COMMON=[
 F("amount","Amount",1.0,0,2),F("radius","Radius (px)",24,0,300),
 F("softness","Softness",0.35,0.01,1),F("threshold","Threshold",0.35,0,1),
 F("scaleAmt","Scale",1.0,0.1,4),F("animSpeed","Animation Speed",1.0,-4,4),
 F("seed","Seed",7,0,100),A("angleCtrl","Angle (deg)",0),
 Pt("centerPt","Center",[0.5,0.5]),C("colorA","Color A","#FFB37A"),C("colorB","Color B","#2A4A8C"),
 E("modeSel","Mode",["Normal","Alternate","Inverted","Luma"],0),B("invertAmt","Invert",False),
 F("edgeAmt","Edge Amount",0.5,0,2),F("noiseAmt","Noise Amount",0.25,0,1),
 F("glowAmt","Glow Amount",0.35,0,2),F("alphaAmt","Alpha Amount",1.0,0,2),
 F("timePhase","Time Phase",0.0,0,10),
]
def spec_params(specs):
    # specs: list of 10 (label,default,min,max)
    return [F(f"s{i+1}",lab,d,lo,hi) for i,(lab,d,lo,hi) in enumerate(specs)]

# ---- V3 pass (gx_missing only; cx_missing untouched) ---------------------
# Original-control relabels for s1..s10 (ids kept, shader roles unchanged),
# COMMON relabels, and EXTRA original params wired via sx_extra() below.
# Hue/angle s-params are radians in the archetype bodies (audit fix: they
# were labelled degrees with degree defaults, i.e. multi-turn rotations).
def _r(lab, d=None, lo=None, hi=None): return (lab, d, lo, hi)
_H = lambda lab="Hue Shift (rad)": _r(lab, 0, -3.2, 3.2)
GX_RELABEL = {
 "sketchify": [_r("Ink Contour Strength"),_r("Ink Texture Depth"),_r("Contour Light Height"),_r("Paper Brightness"),_r("Color Diffuse"),_r("Ink Colorize"),_r("Light Angle (rad)",-0.35,-3.2,3.2),_r("Ink Sharpness"),_r("Ink Highlight"),_H()],
 "chromatown": [_r("Distortion Scale"),_r("Offset"),_r("Turbulence"),_r("Chroma Split"),_r("Chroma Evolution"),_r("Tint Amount"),_r("Hue Shift (rad)",0.26,-3.2,3.2),_r("Saturation"),_r("Brightness"),_r("Glow")],
 "box-bokeh": [_r("Blur Amount Scale"),_r("Blur Mix"),_r("Saturation"),_r("Brightness"),_r("Shape Curve"),_r("Cross Mix"),_r("Rotation (rad)",0.79,-3.2,3.2),_r("Gamma Bias"),_H(),_r("Highlight Glow")],
 "stretch-transition": [_r("Mix"),_r("Stretch Amount"),_r("Travel"),_r("Wave Frequency"),_r("Animation"),_r("Colour Wash"),_r("Direction (rad)",0,-3.2,3.2),_r("Wave Amount"),_H(),_r("Saturation")],
 "symbol-mapper": [_r("Symbol Size Scale"),_r("Symbol Height"),_r("Symbol Width"),_r("Wipe Amount"),_r("Evolution"),_r("Random Evolution Speed"),_r("Wipe Frequency"),_r("Source Opacity"),_r("Symbol Brightness"),_r("Scanline Amount")],
 "electrify": [_r("Arc Density"),_r("Arc Size"),_r("Arc Brightness"),_r("Fall Speed"),_r("Drift Speed"),_r("Crackle"),_r("Crackle Amount"),_r("Source Dim"),_H(),_r("Saturation")],
 "line": [_r("Element Scale"),_r("Line Height"),_r("Line Width"),_r("Curve Amount"),_r("Element Rate"),_r("Element Speed"),_r("Element Frequency"),_r("Source Dim"),_r("Line Brightness"),_r("Element Amount")],
 "rgb-separation": [_r("Separation Scale"),_r("Offset"),_r("Distortion"),_r("Channel Split"),_r("Animation"),_r("Edge Tint"),_H(),_r("Saturation"),_r("Brightness"),_r("Glow")],
 "hacker-text": [_r("Text Scale"),_r("Glyph Height"),_r("Glyph Width"),_r("Scramble Amount"),_r("Refresh Rate"),_r("Rain Speed"),_r("Scramble Frequency"),_r("Source Dim"),_r("Glyph Brightness"),_r("Bar Amount")],
 "bokeh": [_r("Blur Amount Scale"),_r("Blur Mix"),_r("Saturation"),_r("Brightness"),_r("Shape Curve"),_r("Cross Mix"),_r("Rotation (rad)",0,-3.2,3.2),_r("Gamma Bias"),_H(),_r("Highlight Glow")],
 "chromatic-aberration": [_r("Aberration Scale"),_r("Offset"),_r("Distortion"),_r("Channel Split"),_r("Animation"),_r("Edge Tint"),_H(),_r("Saturation"),_r("Brightness"),_r("Glow")],
 "cube-transition": [_r("Mix"),_r("Cube Scale"),_r("Travel"),_r("Wave Frequency"),_r("Animation"),_r("Colour Wash"),_r("Direction (rad)",0,-3.2,3.2),_r("Wave Amount"),_H(),_r("Saturation")],
 "dolly-zoom": [_r("Zoom Amount"),_r("Zoom Scale"),_r("Travel"),_r("Wave Frequency"),_r("Animation"),_r("Colour Wash"),_r("Direction (rad)",0,-3.2,3.2),_r("Wave Amount"),_H(),_r("Saturation")],
 "film-frame": [_r("Frame Scale"),_r("Sprocket Height"),_r("Sprocket Width"),_r("Gate Weave"),_r("Refresh Rate"),_r("Weave Speed"),_r("Weave Frequency"),_r("Source Dim"),_r("Frame Brightness"),_r("Bar Amount")],
 "lomo": [_r("Exposure"),_r("Contrast"),_r("Gamma"),_r("Lift"),_r("Colour Intensity"),_r("Tint Amount"),_r("Hue Shift (rad)",0.17,-3.2,3.2),_r("Saturation"),_r("Grain"),_r("Light Leak Glow")],
 "misfire": [_r("Damage Amount"),_r("Splotch Scale"),_r("Color Amount"),_r("Softness Scale"),_r("Displacement X"),_r("Displacement Y"),_r("Source Blur"),_r("Flicker Glow"),_r("Hue Shift (rad)",0.44,-3.2,3.2),_r("Saturation")],
 "neon": [_r("Edge Strength"),_r("Tube Depth"),_r("Light Height"),_r("Ambient"),_r("Diffuse"),_r("Neon Colorize"),_r("Light Angle (rad)",0.26,-3.2,3.2),_r("Tube Sharpness"),_r("Tube Highlight"),_H()],
 "noir-moderne": [_r("Exposure"),_r("Contrast"),_r("Gamma"),_r("Lift"),_r("Tone Intensity"),_r("Tint Amount"),_H(),_r("Saturation"),_r("Grain"),_r("Glow")],
 "text-tile": [_r("Tile Scale"),_r("Row Height"),_r("Column Width"),_r("Scroll Amount"),_r("Refresh Rate"),_r("Scroll Speed"),_r("Scroll Frequency"),_r("Source Dim"),_r("Text Brightness"),_r("Bar Amount")],
 "whip": [_r("Mix"),_r("Whip Scale"),_r("Travel"),_r("Wave Frequency"),_r("Animation"),_r("Colour Wash"),_r("Direction (rad)",1.57,-3.2,3.2),_r("Wave Amount"),_H(),_r("Saturation")],
 "real-lens-flares": [_r("Flare Density"),_r("Ghost Falloff"),_r("Flare Amount"),_r("Diffusion"),_r("Drift X"),_r("Drift Y"),_r("Source Blur"),_r("Highlight Glow"),_H(),_r("Saturation")],
 "analog": [_r("Interference Density"),_r("Scan Falloff"),_r("Analog Amount"),_r("Diffusion"),_r("Drift X"),_r("Drift Y"),_r("Source Blur"),_r("Screen Glow"),_r("Phase (rad)",-0.26,-3.2,3.2),_r("Saturation")],
 "aura": [_r("Aura Density"),_r("Aura Falloff"),_r("Aura Amount"),_r("Diffusion"),_r("Drift X"),_r("Drift Y"),_r("Source Blur"),_r("Highlight Glow"),_r("Hue Shift (rad)",0.35,-3.2,3.2),_r("Saturation")],
 "carousel": [_r("Mix"),_r("Spin Scale"),_r("Travel"),_r("Wave Frequency"),_r("Animation"),_r("Colour Wash"),_r("Direction (rad)",0,-3.2,3.2),_r("Wave Amount"),_H(),_r("Saturation")],
 "channel-blur": [_r("Blur Amount Scale"),_r("Blur Mix"),_r("Saturation"),_r("Brightness"),_r("Shape Curve"),_r("Cross Mix"),_r("Blur Angle (rad)",0.52,-3.2,3.2),_r("Channel Bias"),_H(),_r("Highlight Glow")],
 "halation": [_r("Halation Density"),_r("Halation Falloff"),_r("Halation Amount"),_r("Diffusion"),_r("Drift X"),_r("Drift Y"),_r("Source Blur"),_r("Highlight Glow"),_r("Hue Shift (rad)",-0.17,-3.2,3.2),_r("Saturation")],
 "hud-components": [_r("Element Scale"),_r("Element Height"),_r("Element Width"),_r("Animation Amount"),_r("Refresh Rate"),_r("Animation Speed"),_r("Animation Frequency"),_r("Source Dim"),_r("Element Brightness"),_r("Bar Amount")],
 "lower-thirds": [_r("Bar Scale"),_r("Bar Height"),_r("Bar Width"),_r("Animation Amount"),_r("Refresh Rate"),_r("Animation Speed"),_r("Animation Frequency"),_r("Source Dim"),_r("Bar Brightness"),_r("Accent Amount")],
 "spotlight": [_r("Spot Strength"),_r("Surface Depth"),_r("Light Height"),_r("Ambient"),_r("Diffuse"),_r("Spot Colorize"),_r("Light Angle (rad)",0,-3.2,3.2),_r("Specular Power"),_r("Specular Amount"),_H()],
 "turbulence": [_r("Warp Scale"),_r("Offset"),_r("Turbulence Amount"),_r("Chromatic Split"),_r("Evolution"),_r("Edge Tint"),_H(),_r("Saturation"),_r("Brightness"),_r("Glow")],
}
# slug -> (colorA, colorB, centerPt, radius, threshold)
GX_COMMON = {
 "sketchify": ("Ink Color","Paper Color","Light Position","Contour Radius (px)","Ink Threshold"),
 "chromatown": ("Tint Color A","Tint Color B","Chroma Center","Distortion Radius (px)","Alpha Threshold"),
 "box-bokeh": ("Highlight Color","Shadow Color","Blur Center","Blur Radius (px)","Highlight Threshold"),
 "stretch-transition": ("Wash Color A","Wash Color B","Stretch Center","Travel Radius (px)","Wash Threshold"),
 "symbol-mapper": ("Color 1","Color 2","Grid Position","Symbol Radius (px)","Brightness Threshold"),
 "electrify": ("Arc Color A","Arc Color B","Arc Center","Arc Radius (px)","Edge Threshold"),
 "line": ("Path Color","Element Color","Start Point","Line Radius (px)","Element Threshold"),
 "rgb-separation": ("Red Tint","Blue Tint","Channel Center","Separation Radius (px)","Edge Threshold"),
 "hacker-text": ("Glyph Color","Background Tint","Text Position","Glyph Radius (px)","Glyph Threshold"),
 "bokeh": ("Highlight Color","Shadow Color","Blur Center","Blur Radius (px)","Highlight Threshold"),
 "chromatic-aberration": ("Fringe Color A","Fringe Color B","Lens Center","Aberration Radius (px)","Edge Threshold"),
 "cube-transition": ("Wash Color A","Wash Color B","Cube Center","Travel Radius (px)","Wash Threshold"),
 "dolly-zoom": ("Wash Color A","Wash Color B","Warp Center","Zoom Radius (px)","Wash Threshold"),
 "film-frame": ("Frame Color","Leak Color","Frame Position","Frame Radius (px)","Frame Threshold"),
 "lomo": ("Highlight Tint","Shadow Tint","Leak Position","Leak Radius (px)","Tone Threshold"),
 "misfire": ("Funk Color","Splotch Color","Damage Center","Damage Radius (px)","Damage Threshold"),
 "neon": ("Neon Color A","Neon Color B","Neon Center","Glow Radius (px)","Edge Threshold"),
 "noir-moderne": ("Light Color","Shadow Color","Light Position","Light Radius (px)","Tone Threshold"),
 "text-tile": ("Text Color A","Text Color B","Tile Position","Tile Radius (px)","Glyph Threshold"),
 "whip": ("Wash Color A","Wash Color B","Whip Center","Travel Radius (px)","Wash Threshold"),
 "real-lens-flares": ("Core Color","Ghost Color","Flare Position","Flare Radius (px)","Highlight Threshold"),
 "analog": ("Signal Tint","Scan Color","Screen Center","Interference Radius (px)","Signal Threshold"),
 "aura": ("Aura Color A","Aura Color B","Aura Position","Aura Radius (px)","Highlight Threshold"),
 "carousel": ("Wash Color A","Wash Color B","Carousel Center","Travel Radius (px)","Wash Threshold"),
 "channel-blur": ("Red Tint","Blue Tint","Blur Center","Blur Radius (px)","Highlight Threshold"),
 "halation": ("Glow Color","Shadow Tint","Halation Center","Halation Radius (px)","Highlight Threshold"),
 "hud-components": ("HUD Color A","HUD Color B","Element Position","Element Radius (px)","Element Threshold"),
 "lower-thirds": ("Background Bar Color","Accent Color","Bar Anchor","Bar Radius (px)","Bar Threshold"),
 "spotlight": ("Spot Color","Shadow Color","Spot Position","Spot Radius (px)","Light Threshold"),
 "turbulence": ("Tint Color A","Tint Color B","Warp Center","Warp Radius (px)","Edge Threshold"),
}
GX_TRANSITIONS = {"stretch-transition","cube-transition","whip","carousel",
                  "channel-blur"}
# EXTRA slots: (id, extension label, default, min, max, kind)
_XSLOTS = [
 ("xMix","Extension: Mix (%)",100,0,100,"f"),
 ("xSoft","Extension: Softness (%)",0,0,100,"f"),
 ("xChroma","Extension: Chroma (px)",0,-80,80,"f"),
 ("xExposure","Extension: Exposure (stops)",0,-3,3,"f"),
 ("xSat","Extension: Saturation (%)",100,0,300,"f"),
 ("xGlow","Extension: Glow (%)",0,0,300,"f"),
 ("xVig","Extension: Vignette (%)",0,0,100,"f"),
 ("xGrain","Extension: Grain (%)",0,0,100,"f"),
 ("xContrast","Extension: Contrast (%)",100,0,300,"f"),
 ("xHue","Extension: Hue (deg)",0,-180,180,"f"),
 ("xScan","Extension: Scanlines (%)",0,0,100,"f"),
 ("xGrid","Extension: Grid Density",0,0,240,"f"),
 ("xTint","Extension: Tint Color","#FFFFFF",None,None,"c"),
 ("xPos","Extension: Position",[0.5,0.5],None,None,"p"),
]
# slug -> {slot: (original label, default or None)}
EXTRA = {
 "sketchify": {"xSoft":("Color Smoothness (%)",None),"xMix":("Effect Opacity (%)",None),"xSat":("Saturation (%)",None),"xContrast":("Contrast (%)",None),"xExposure":("Brightness (stops)",None),"xTint":("Ink Tint",None),"xGrain":("Paper Grain (%)",None),"xVig":("Vignette (%)",None)},
 "chromatown": {"xSoft":("Blur (%)",None),"xVig":("Falloff (%)",None),"xTint":("Tint Color",None),"xSat":("Saturation (%)",None),"xContrast":("Contrast (%)",None),"xChroma":("Chroma Offset (px)",None),"xHue":("Hue Shift (deg)",None),"xExposure":("Brightness (stops)",None)},
 "box-bokeh": {"xExposure":("Exposure (stops)",None),"xGlow":("Highlight Boost (%)",None),"xSat":("Saturation (%)",None),"xHue":("Hue Shift (deg)",None),"xVig":("Vignette (%)",None),"xSoft":("Bokeh Softness (%)",None),"xPos":("Focus Center",None),"xContrast":("Contrast (%)",None)},
 "stretch-transition": {"xMix":("Transition B Mix (%)",None),"xSoft":("Motion Blur (%)",None),"xChroma":("Chromatic Aberration (px)",None),"xExposure":("Exposure (stops)",None),"xSat":("Saturation (%)",None),"xVig":("Vignette (%)",None),"xGrain":("Grain (%)",None),"xContrast":("Contrast (%)",None)},
 "symbol-mapper": {"xGrid":("Columns",48),"xScan":("Scanlines (%)",25),"xGlow":("Glow (%)",None),"xMix":("Effect Opacity (%)",None),"xTint":("Symbol Color",None),"xSat":("Color Saturation (%)",None),"xContrast":("Contrast (%)",None),"xPos":("Position",None)},
 "electrify": {"xGlow":("Arc Glow (%)",None),"xTint":("Arc Color",None),"xExposure":("Brightness (stops)",None),"xSat":("Saturation (%)",None),"xContrast":("Contrast (%)",None),"xChroma":("Chromatic Aberration (px)",None),"xVig":("Vignette (%)",None),"xGrain":("Noise (%)",None)},
 "line": {"xPos":("End Point",None),"xTint":("Line Color",None),"xGlow":("Line Glow (%)",None),"xMix":("Line Opacity (%)",None),"xSoft":("Line Softness (%)",None),"xSat":("Saturation (%)",None),"xExposure":("Brightness (stops)",None),"xGrid":("Grid Density",None)},
 "rgb-separation": {"xChroma":("Channel Offset (px)",None),"xHue":("Hue Shift (deg)",None),"xSat":("Saturation (%)",None),"xContrast":("Contrast (%)",None),"xExposure":("Brightness (stops)",None),"xVig":("Falloff (%)",None),"xSoft":("Blur (%)",None),"xPos":("Separation Center",None)},
 "hacker-text": {"xScan":("Scanlines (%)",30),"xGrid":("Columns",64),"xTint":("Text Color",None),"xGlow":("Text Glow (%)",None),"xMix":("Text Opacity (%)",None),"xSat":("Saturation (%)",None),"xContrast":("Contrast (%)",None),"xExposure":("Brightness (stops)",None)},
 "bokeh": {"xGlow":("Highlight Boost (%)",None),"xSoft":("Bokeh Softness (%)",None),"xExposure":("Exposure (stops)",None),"xSat":("Saturation (%)",None),"xPos":("Focus Center",None),"xVig":("Vignette (%)",None),"xHue":("Hue Shift (deg)",None),"xContrast":("Contrast (%)",None)},
 "chromatic-aberration": {"xChroma":("Aberration Amount (px)",None),"xPos":("Focus Center",None),"xVig":("Falloff (%)",None),"xSoft":("Blur (%)",None),"xSat":("Saturation (%)",None),"xContrast":("Contrast (%)",None),"xExposure":("Brightness (stops)",None),"xHue":("Chromatic Rotation (deg)",None)},
 "cube-transition": {"xMix":("Transition B Mix (%)",None),"xSoft":("Motion Blur (%)",None),"xExposure":("Exposure (stops)",None),"xSat":("Saturation (%)",None),"xChroma":("Chromatic Aberration (px)",None),"xVig":("Vignette (%)",None),"xContrast":("Contrast (%)",None),"xGrain":("Grain (%)",None)},
 "dolly-zoom": {"xExposure":("Exposure (stops)",None),"xSat":("Saturation (%)",None),"xContrast":("Contrast (%)",None),"xChroma":("Chromatic Aberration (px)",None),"xVig":("Vignette (%)",None),"xSoft":("Blur (%)",None),"xPos":("Zoom Center",None),"xGrain":("Grain (%)",None)},
 "film-frame": {"xGrid":("Sprocket Columns",24),"xScan":("Gate Lines (%)",None),"xTint":("Frame Tint",None),"xVig":("Vignette (%)",None),"xGrain":("Grain (%)",None),"xExposure":("Exposure (stops)",None),"xSat":("Saturation (%)",None),"xContrast":("Contrast (%)",None)},
 "lomo": {"xVig":("Vignette (%)",None),"xTint":("Light Leak Tint",None),"xGlow":("Light Leak Glow (%)",None),"xSat":("Saturation (%)",None),"xContrast":("Contrast (%)",None),"xExposure":("Exposure (stops)",None),"xGrain":("Grain (%)",None),"xHue":("Hue Shift (deg)",None)},
 "misfire": {"xGrain":("Grain Amount (%)",None),"xScan":("Scratch Lines (%)",None),"xVig":("Vignette (%)",None),"xExposure":("Fading (stops)",None),"xSat":("Saturation (%)",None),"xContrast":("Contrast (%)",None),"xSoft":("Softness (%)",None),"xTint":("Funk Tint",None)},
 "neon": {"xGlow":("Neon Glow (%)",None),"xTint":("Neon Color",None),"xExposure":("Brightness (stops)",None),"xSat":("Saturation (%)",None),"xContrast":("Contrast (%)",None),"xChroma":("Chromatic Aberration (px)",None),"xVig":("Vignette (%)",None),"xSoft":("Glow Softness (%)",None)},
 "noir-moderne": {"xVig":("Vignette (%)",None),"xScan":("Venetian Pattern (%)",None),"xExposure":("Brightness (stops)",None),"xContrast":("Contrast (%)",None),"xSat":("Saturation (%)",None),"xGrain":("Grain (%)",None),"xTint":("Tint Color",None),"xSoft":("Softness (%)",None)},
 "text-tile": {"xGrid":("Columns",48),"xScan":("Scanlines (%)",15),"xTint":("Text Color",None),"xMix":("Text Opacity (%)",None),"xGlow":("Text Glow (%)",None),"xSat":("Saturation (%)",None),"xPos":("Position",None),"xExposure":("Brightness (stops)",None)},
 "whip": {"xMix":("Transition B Mix (%)",None),"xSoft":("Motion Blur (%)",None),"xChroma":("Chromatic Aberration (px)",None),"xExposure":("Exposure (stops)",None),"xSat":("Saturation (%)",None),"xVig":("Vignette (%)",None),"xGrain":("Grain (%)",None),"xContrast":("Contrast (%)",None)},
 "real-lens-flares": {"xGlow":("Flare Glow (%)",None),"xTint":("Flare Color",None),"xPos":("Light Position",None),"xExposure":("Brightness (stops)",None),"xSat":("Saturation (%)",None),"xContrast":("Contrast (%)",None),"xChroma":("Chromatic Aberration (px)",None),"xVig":("Vignette (%)",None)},
 "analog": {"xScan":("Scan Lines (%)",35),"xGrid":("Pixel Grid",96),"xSat":("Saturation (%)",None),"xExposure":("Screen Brightness (stops)",None),"xContrast":("Image Contrast (%)",None),"xHue":("Phase (deg)",None),"xTint":("Tint Color",None),"xSoft":("Softness (%)",None)},
 "aura": {"xGlow":("Aura Glow (%)",None),"xTint":("Aura Color",None),"xSoft":("Aura Softness (%)",None),"xExposure":("Brightness (stops)",None),"xSat":("Saturation (%)",None),"xHue":("Hue Shift (deg)",None),"xVig":("Vignette (%)",None),"xPos":("Aura Center",None)},
 "carousel": {"xMix":("Transition B Mix (%)",None),"xSoft":("Motion Blur (%)",None),"xExposure":("Exposure (stops)",None),"xSat":("Saturation (%)",None),"xChroma":("Chromatic Aberration (px)",None),"xVig":("Vignette (%)",None),"xContrast":("Contrast (%)",None),"xGrain":("Grain (%)",None)},
 "channel-blur": {"xMix":("Mix (%)",50),"xChroma":("Channel Offset (px)",None),"xExposure":("Brightness (stops)",None),"xContrast":("Contrast (%)",None),"xSat":("Saturation (%)",None),"xSoft":("Blur Softness (%)",None),"xHue":("Hue Shift (deg)",None),"xVig":("Vignette (%)",None)},
 "halation": {"xGlow":("Halation Glow (%)",None),"xTint":("Halation Color",None),"xSoft":("Halation Softness (%)",None),"xExposure":("Exposure (stops)",None),"xSat":("Saturation (%)",None),"xContrast":("Contrast (%)",None),"xVig":("Vignette (%)",None),"xGrain":("Grain (%)",None)},
 "hud-components": {"xGrid":("Grid Density",32),"xScan":("Scanlines (%)",10),"xTint":("HUD Color",None),"xGlow":("HUD Glow (%)",None),"xMix":("HUD Opacity (%)",None),"xPos":("HUD Position",None),"xSat":("Saturation (%)",None),"xExposure":("Brightness (stops)",None)},
 "lower-thirds": {"xGrid":("Bar Segments",12),"xTint":("Bar Color",None),"xMix":("Bar Opacity (%)",None),"xSoft":("Bar Softness (%)",None),"xGlow":("Accent Glow (%)",None),"xSat":("Saturation (%)",None),"xExposure":("Brightness (stops)",None),"xPos":("Bar Position",None)},
 "spotlight": {"xPos":("Light Position",None),"xVig":("Falloff (%)",None),"xTint":("Light Color",None),"xExposure":("Brightness (stops)",None),"xSat":("Saturation (%)",None),"xContrast":("Contrast (%)",None),"xGlow":("Light Glow (%)",None),"xSoft":("Cone Softness (%)",None)},
 "turbulence": {"xSoft":("Blur (%)",None),"xChroma":("Chromatic Aberration (px)",None),"xExposure":("Brightness (stops)",None),"xSat":("Saturation (%)",None),"xHue":("Hue Shift (deg)",None),"xVig":("Vignette (%)",None),"xTint":("Tint Color",None),"xContrast":("Contrast (%)",None)},
}
def _extra_params(slug):
    out = []
    if slug in GX_TRANSITIONS:
        out.append(L("toLayer", "Transition B"))
    listed = EXTRA.get(slug, {})
    for (i, lab, d, lo, hi, kind) in _XSLOTS:
        if i in listed:
            lab, dd = listed[i]
            if dd is not None: d = dd
        if kind == "c": out.append(C(i, lab, d))
        elif kind == "p": out.append(Pt(i, lab, list(d)))
        else: out.append(F(i, lab, d, lo, hi))
    return out

EXTRA_GLSL = r"""
vec4 sx_extra(vec4 q_in, vec2 q_uv) {
    vec4 q = fx_straight(q_in);
    vec4 q_src = sx_srcS(q_uv);
    TRANS_HOOK
    q.rgb *= exp2(xExposure);
    q.rgb = (q.rgb - 0.18) * (xContrast * 0.01) + 0.18;
    q.rgb = sx_hsvAdj(max(q.rgb, vec3(0.0)), xHue * 0.0174533, xSat * 0.01);
    if (xSoft > 0.1 || xGlow > 0.1) {
        vec4 q_bl = fx_straight(fx_blur_src(q_uv, 18.0, 16));
        q.rgb = mix(q.rgb, q_bl.rgb, clamp(xSoft * 0.01, 0.0, 1.0) * 0.7);
        q.a = clamp(mix(q.a, q_bl.a, clamp(xSoft * 0.01, 0.0, 1.0) * 0.5),
                    0.0, 1.0);
        float q_k = smoothstep(0.35, 1.0, sx_lum(q_bl.rgb));
        q.rgb += q_bl.rgb * q_k * xGlow * 0.01;
        q.a = clamp(max(q.a, q_bl.a * q_k * clamp(xGlow * 0.01, 0.0, 1.0)),
                    0.0, 1.0);
    }
    if (abs(xChroma) > 0.05) {
        vec2 q_off = fx_uv(vec2(xChroma, 0.0));
        q.r = mix(q.r, sx_srcS(q_uv + q_off).r,
                  clamp(abs(xChroma) * 0.02, 0.0, 0.85));
        q.b = mix(q.b, sx_srcS(q_uv - q_off).b,
                  clamp(abs(xChroma) * 0.02, 0.0, 0.85));
    }
    vec3 q_tint = max(xTint.rgb, vec3(0.0));
    q.rgb *= mix(vec3(1.0), q_tint / max(sx_lum(q_tint), 0.001), 0.3);
    if (xVig > 0.1) {
        float q_d = length((q_uv - xPos)
                    * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0));
        q.rgb *= mix(1.0, smoothstep(1.0, 0.3, q_d * 1.3), xVig * 0.01);
    }
    if (xScan > 0.1) {
        float q_s = 0.5 + 0.5 * sin(q_uv.y * aurea.region.w * 3.14159265);
        q.rgb *= 1.0 - xScan * 0.01 * q_s * 0.6;
    }
    if (xGrid > 0.5) {
        vec2 q_g = abs(fract(q_uv * xGrid) - 0.5);
        float q_line = smoothstep(0.46, 0.5, max(q_g.x, q_g.y));
        q.rgb *= 1.0 - q_line * 0.35;
        q.a = clamp(max(q.a, q_line * 0.35), 0.0, 1.0);
    }
    if (xGrain > 0.1) {
        float q_n = fx_hash(floor(fx_px(q_uv)) + seed * 13.7
                            + floor(aurea.time.y) * 0.71) - 0.5;
        q.rgb = max(q.rgb + q_n * xGrain * 0.005, vec3(0.0));
    }
    q.rgb = mix(q_src.rgb, max(q.rgb, vec3(0.0)),
                clamp(xMix * 0.01, 0.0, 1.0));
    q.a = clamp(mix(q_src.a, q.a, clamp(xMix * 0.01, 0.0, 1.0)), 0.0, 1.0);
    return fx_out(q);
}
"""
TRANS_HOOK_GLSL = r"""
    if (toLayer_connected) {
        vec4 q_b = fx_straight(textureLod(toLayer, q_uv, 0.0));
        float q_f = clamp(s1, 0.0, 1.0) * clamp(xMix * 0.01, 0.0, 1.0);
        vec4 q_pa = vec4(q.rgb * q.a, q.a);
        vec4 q_pb = vec4(q_b.rgb * q_b.a, q_b.a);
        q = fx_straight(mix(q_pa, q_pb, q_f));
    }
"""


def add(bundle,slug,name,category,vendor,summary,specs,body,margin=160):
    core=spec_params(specs)
    common=copy.deepcopy(COMMON)
    extra=[]
    if bundle=="gx_missing":
        for q,(lab,d,lo,hi) in zip(core,GX_RELABEL[slug]):
            q["label"]=lab
            if d is not None: q["default"]=d
            if lo is not None: q["min"]=lo
            if hi is not None: q["max"]=hi
        ca,cb,cp,rad,thr=GX_COMMON[slug]
        rel={"colorA":ca,"colorB":cb,"centerPt":cp,"radius":rad,
             "threshold":thr,"amount":"Effect Mix","seed":"Random Seed",
             "timePhase":"Evolution Phase","modeSel":"Color Mode",
             "alphaAmt":"Alpha Mix","scaleAmt":"Scale",
             "animSpeed":"Evolution Speed","angleCtrl":"Angle",
             "edgeAmt":"Edge Amount","noiseAmt":"Noise Amount",
             "glowAmt":"Glow Amount","softness":"Softness",
             "invertAmt":"Invert"}
        for q in common:
            if q["id"] in rel: q["label"]=rel[q["id"]]
            if q["id"]=="modeSel":
                q["options"]=["Normal","Hue Shift","Channel Swap","Monochrome"]
            if q["id"]=="amount": q["max"]=1
        extra=_extra_params(slug)
    params=core+extra+common+copy.deepcopy(DETAIL)+copy.deepcopy(FINISH)
    if bundle=="gx_missing": params=params+ext_params()
    assert (80 if bundle=="gx_missing" else 50)<=len(params)<=252,(slug,len(params))
    assert len(category)<=32,category
    en=f"{summary} Independent counterpart of the {vendor} effect \"{name}\" for AUREA, written from scratch. Not affiliated with or endorsed by {vendor}."
    pt=f"{summary} Equivalente independente do efeito \"{name}\" para o AUREA, escrito do zero. Sem vinculo com {vendor}."
    assert len(en)<=512 and len(pt)<=512,(slug,len(en))
    defaults={q["id"]:q["default"] for q in params if q["type"] not in ("layerImage","curve","gradient")}
    presets=[{"id":"default","name":"Default","set":defaults}]+make_presets(params)
    if bundle=="gx_missing":
        hook=TRANS_HOOK_GLSL if slug in GX_TRANSITIONS else ""
        pass1=(HELPERS+body+EXTRA_GLSL.replace("TRANS_HOOK",hook)+DETAIL_GLSL
               +"\nvec4 aurea_main(vec2 uv) { return sx_detail(sx_extra(sx_core(uv), uv), uv); }\n")
    else:
        pass1=HELPERS+body+DETAIL_GLSL+"\nvec4 aurea_main(vec2 uv) { return sx_detail(sx_core(uv), uv); }\n"
    vid="borisfx-continuum" if bundle=="cx_missing" else "red-giant"
    manifest={"aureaPlugin":3.1,"id":f"community.{vid}.{slug}","version":"1.0.0",
      "author":"aurea-plugins (independent implementation)",
      "name":{"en":name,"pt-BR":name},"description":{"en":en,"pt-BR":pt},
      "category":category,"kind":"shader","params":params,"presets":presets,
      "passes":[{"shader":"pass1.frag","target":"fxa"},
                {"shader":"pass2.frag","target":"fxb","scale":0.25,"inputs":{"fxa":"fxa"}},
                {"shader":"pass3.frag","inputs":{"fxa":"fxa","fxb":"fxb"}}],
      "margin":margin}
    pass3 = HELPERS + PASS3.replace("GXV3HOOK", "q_c = gx_v3_apply(q_c, q_src, uv);" if bundle=="gx_missing" else "")
    if bundle=="gx_missing": pass3 = EXT_GLSL + pass3; manifest["version"]="3.1.0"
    PLUGINS.append((bundle,slug,manifest,[pass1,PASS2,pass3]))

# ---- archetype bodies: sx_core(uv) -> premultiplied. s1..s10 specific. ----
PRE=r"""
vec4 sx_core(vec2 uv) {
    float t = aurea.time.x * animSpeed + timePhase;
    vec2 asp = vec2(aurea.region.z / max(aurea.region.w,1.0), 1.0);
    vec2 pc = (uv - centerPt) * asp;
    vec4 src = sx_srcS(uv);
    float lum = sx_lum(src.rgb);
"""
POST=r"""
    q.rgb += mix(colorB.rgb, colorA.rgb, lum) * glowAmt * softness * 0.04;
    if (invertAmt > 0.5) q.rgb = mix(q.rgb, vec3(1.0) - clamp(q.rgb,0.0,1.0), 0.85);
    if (modeSel > 2.5) q.rgb = mix(q.rgb, vec3(sx_lum(q.rgb)), 0.7);
    else if (modeSel > 1.5) q.rgb = mix(q.rgb, q.rgb.bgr, 0.55);
    else if (modeSel > 0.5) q.rgb = sx_hsvAdj(q.rgb, angleCtrl * 0.35, 1.0 + edgeAmt * 0.25);
    q.rgb = mix(src.rgb, q.rgb, clamp(amount, 0.0, 1.0));
    q.a = clamp(mix(src.a, q.a, clamp(amount,0.0,1.0)) * alphaAmt, 0.0, 1.0);
    return fx_out(q);
}
"""
def body(inner): return PRE+inner+POST

GRADE=body(r"""
    vec3 c = src.rgb;
    c = pow(max(c,vec3(0.0)), vec3(1.0/max(s3,0.05))) * s1;
    c = (c - 0.5) * s2 + 0.5 + s4 * 0.1;
    float l = sx_lum(c);
    vec3 tint = mix(colorB.rgb, colorA.rgb, smoothstep(threshold-softness, threshold+softness, l));
    c = mix(c, tint * (0.25 + l * s5), clamp(s6,0.0,1.0));
    c = sx_hsvAdj(max(c,vec3(0.0)), s7, s8);
    c += (fx_noise(fx_px(uv)*0.08*scaleAmt + seed) - 0.5) * noiseAmt * s9 * 0.2;
    c += vec3(smoothstep(0.75,1.0,l)) * glowAmt * s10 * 0.3;
    vec4 q = vec4(max(c,vec3(0.0)), src.a);
""")
POSTER=body(r"""
    vec4 b = sx_srcS(uv + fx_uv(vec2(radius*0.15*s9)));
    vec3 c = mix(src.rgb, b.rgb, clamp(s4,0.0,1.0));
    float steps = max(s1, 2.0);
    c = floor(clamp(c,0.0,1.0) * steps + s2) / steps;
    c = sx_hsvAdj(c, s7, s8) * s3 + s5 * 0.05;
    float e = sx_edge(uv, 2.0);
    c = mix(c, colorB.rgb, clamp(e * edgeAmt * s6, 0.0, 1.0));
    c = mix(c, colorA.rgb * sx_lum(c), clamp(s10,0.0,1.0) * smoothstep(threshold,1.0,lum));
    c += (fx_hash(floor(fx_px(uv)/max(scaleAmt*4.0,1.0)) + seed) - 0.5) * noiseAmt * 0.15;
    vec4 q = vec4(max(c,vec3(0.0)), src.a);
""")
BLURD=body(r"""
    vec2 dirv = fx_dir(angleCtrl + s7);
    vec4 acc = vec4(0.0); float wsum = 0.0;
    for (int i=0;i<24;i++) {
        float f = (float(i)/23.0 - 0.5) * 2.0;
        vec2 off = dirv * f * radius * s1 + vec2(-dirv.y,dirv.x) * sin(f*3.14159*s5) * radius * s6;
        float w = exp(-f*f*3.0/max(softness,0.05)) * (1.0 + s8*f);
        acc += fx_src(uv + fx_uv(off)) * w; wsum += w;
    }
    vec4 bl = fx_straight(acc / max(wsum,1e-5));
    vec3 c = mix(src.rgb, bl.rgb, clamp(s2,0.0,1.0));
    c = sx_hsvAdj(c, s9, s3) * s4;
    c += vec3(smoothstep(threshold,1.0,sx_lum(bl.rgb))) * glowAmt * s10 * 0.25;
    c += (fx_noise(fx_px(uv)*0.05*scaleAmt+seed)-0.5)*noiseAmt*0.1;
    vec4 q = vec4(max(c,vec3(0.0)), mix(src.a, bl.a, clamp(s2,0.0,1.0)));
""")
EDGE=body(r"""
    vec2 g = sx_grad(uv, max(radius*0.1,1.0));
    float e = length(g);
    vec3 nrm = normalize(vec3(-g.x*s1, -g.y*s1, s2));
    vec3 ldir = normalize(vec3(fx_dir(angleCtrl+s7), s3));
    float dif = clamp(dot(nrm,ldir)*0.5+0.5, 0.0, 1.0);
    vec3 c = src.rgb * (s4 + dif * s5);
    c = mix(c, colorA.rgb * dif, clamp(s6,0.0,1.0) * smoothstep(threshold, threshold+softness, e*4.0));
    c += colorB.rgb * pow(dif, max(s8,1.0)) * glowAmt * s9;
    c = sx_hsvAdj(max(c,vec3(0.0)), s10, scaleAmt);
    c += (fx_noise(fx_px(uv)*0.1+seed)-0.5)*noiseAmt*0.12;
    vec4 q = vec4(max(c,vec3(0.0)), src.a);
""")
PARTICLE=body(r"""
    vec3 c = src.rgb * s8;
    float dens = s1 * scaleAmt;
    for (int i=0;i<28;i++) {
        float fi = float(i);
        vec2 h = fx_hash2(vec2(fi*3.7+seed, fi*9.1));
        vec2 p = vec2(fract(h.x + t*0.02*s5*(0.5+h.y)), fract(h.y + t*0.05*s4*(0.4+h.x)));
        p.x += sin(t*s6 + fi)*0.02*s7;
        float d = length((uv-p)*asp);
        float r = (0.004 + h.x*0.012) * s2 * (0.5+radius/60.0);
        float m = smoothstep(r, r*softness*0.4, d);
        c += mix(colorA.rgb, colorB.rgb, h.y) * m * s3 * (0.4+glowAmt);
    }
    c = sx_hsvAdj(max(c,vec3(0.0)), s9, s10);
    c += vec3(smoothstep(threshold,1.0,lum))*edgeAmt*0.1;
    c += (fx_noise(fx_px(uv)*0.07+seed)-0.5)*noiseAmt*0.08;
    vec4 q = vec4(max(c,vec3(0.0)), src.a);
""")
WARP=body(r"""
    float r2 = dot(pc,pc);
    vec2 wuv = uv + fx_uv(pc * (s1*r2 + s2) * radius * 0.4 / asp);
    wuv += fx_uv(vec2(fx_noise(uv*6.0*scaleAmt+seed+t*0.3*s5)-0.5,
                      fx_noise(uv*6.0*scaleAmt+seed+40.0-t*0.3*s5)-0.5) * radius * s3);
    vec3 c;
    c.r = sx_srcS(wuv + fx_uv(pc*s4*radius*0.1/asp)).r;
    c.g = sx_srcS(wuv).g;
    c.b = sx_srcS(wuv - fx_uv(pc*s4*radius*0.1/asp)).b;
    float a = sx_srcS(wuv).a;
    c = sx_hsvAdj(c, s7, s8) * s9;
    c += colorA.rgb * smoothstep(threshold,1.0,sx_lum(c)) * glowAmt * s10 * 0.3;
    c = mix(c, colorB.rgb, clamp(s6,0.0,1.0)*smoothstep(0.6,1.2,length(pc)));
    c += (fx_noise(fx_px(uv)*0.06+seed)-0.5)*noiseAmt*0.1;
    vec4 q = vec4(max(c,vec3(0.0)), a);
""")
OVERLAY=body(r"""
    float n = fx_fbm(uv*4.0*scaleAmt + vec2(t*0.05*s5, -t*0.03*s6) + seed, 4);
    float m = smoothstep(threshold-softness, threshold+softness, n*s1 + (1.0-lum)*s2);
    vec3 fog = mix(colorB.rgb, colorA.rgb, n);
    vec3 c = mix(src.rgb, fog, clamp(m*s3,0.0,1.0));
    vec4 bl = fx_straight(fx_blur_src(uv, radius*s4, 24));
    c = mix(c, bl.rgb, clamp(s7,0.0,1.0));
    c += vec3(smoothstep(0.6,1.0,lum)) * glowAmt * s8 * 0.4;
    c = sx_hsvAdj(max(c,vec3(0.0)), s9, s10);
    c += (fx_hash(floor(fx_px(uv)/3.0)+seed+floor(t*12.0))-0.5)*noiseAmt*0.15;
    c += vec3(sx_edge(uv,2.0))*edgeAmt*0.08;
    vec4 q = vec4(max(c,vec3(0.0)), src.a);
""")
GEN=body(r"""
    vec2 gp = floor(uv * vec2(48.0,27.0) * scaleAmt * s1);
    vec2 cell = fract(uv * vec2(48.0,27.0) * scaleAmt * s1);
    float h = fx_hash(gp + seed + floor(t*s5)*7.0);
    float on = step(threshold, h) * step(abs(cell.y-0.5), s2*0.5) * step(abs(cell.x-0.5), s3*0.5);
    float bar = smoothstep(softness,0.0,abs(uv.y - (0.5+sin(t*s6+uv.x*6.28*s7)*0.2*s4)));
    vec3 c = src.rgb * s8;
    c += mix(colorA.rgb,colorB.rgb,h) * on * s9 * (0.5+glowAmt);
    c += colorA.rgb * bar * s10 * 0.6;
    c = sx_hsvAdj(max(c,vec3(0.0)), angleCtrl*0.2, 1.0+edgeAmt*0.2);
    c += (fx_noise(fx_px(uv)*0.09+seed)-0.5)*noiseAmt*0.1;
    vec4 q = vec4(max(c,vec3(0.0)), max(src.a, on*0.8));
""")
RESTORE=body(r"""
    vec4 bl = fx_straight(fx_blur_src(uv, radius*s1, 32));
    float e = sx_edge(uv, 2.0);
    float keep = smoothstep(threshold, threshold+softness, e*3.0);
    vec3 c = mix(bl.rgb, src.rgb, clamp(keep*s2 + (1.0-s3), 0.0, 1.0));
    c += (src.rgb - bl.rgb) * s4;
    c = sx_hsvAdj(max(c,vec3(0.0)), s7, s8) * s5 + s6*0.03;
    c = mix(c, colorA.rgb*sx_lum(c), clamp(s9,0.0,1.0)*smoothstep(0.7,1.0,lum));
    c += colorB.rgb * glowAmt * s10 * 0.05;
    c += (fx_noise(fx_px(uv)*0.08*scaleAmt+seed)-0.5)*noiseAmt*0.06;
    vec4 q = vec4(max(c,vec3(0.0)), src.a);
""")
TRANS=body(r"""
    float prog = clamp(s1 + sin(t*s5)*s6*0.1, 0.0, 1.0);
    vec2 wuv = centerPt + (uv-centerPt) * (1.0 + prog*s2*scaleAmt);
    wuv += fx_uv(fx_dir(angleCtrl+s7) * prog * radius * s3);
    wuv.x += sin(uv.y*12.0*s4 + t*2.0) * prog * 0.02 * s8;
    vec4 s = sx_srcS(wuv);
    vec3 c = sx_hsvAdj(s.rgb, s9, s10);
    float m = smoothstep(threshold-softness, threshold+softness, prog + (fx_noise(uv*5.0+seed)-0.5)*noiseAmt);
    c = mix(c, colorA.rgb, m*s6*0.4);
    c += colorB.rgb * glowAmt * m*(1.0-m)*4.0*0.3;
    c += vec3(sx_edge(uv,2.0))*edgeAmt*0.05;
    vec4 q = vec4(max(c,vec3(0.0)), s.a);
""")

def sp(*rows): return list(rows)
CX=[
("night-vision","BCC+ Night Vision","BCC Art Looks","Green phosphor night-vision look with gain, noise and vignette.",GRADE,sp(("Gain",1.6,0,4),("Contrast",1.2,0,3),("Gamma",0.8,0.2,3),("Black Level",0,0,1),("Phosphor Intensity",1.2,0,3),("Tint Amount",0.9,0,1),("Hue Shift (deg)",0,-180,180),("Saturation",0.4,0,3),("Noise",0.7,0,2),("Highlight Bloom",0.8,0,3))),
("infrared","BCC+ Infrared","BCC Art Looks","False-colour infrared film look with foliage glow.",GRADE,sp(("Exposure",1.3,0,4),("Contrast",1.1,0,3),("Gamma",0.9,0.2,3),("Lift",0.05,0,1),("IR Intensity",1.4,0,3),("False Color",0.85,0,1),("Hue Shift (deg)",20,-180,180),("Saturation",1.3,0,3),("Grain",0.4,0,2),("Glow",0.7,0,3))),
("posterize","BCC Posterize","BCC Art Looks","Reduces tonal levels per channel with edge options.",POSTER,sp(("Levels",6,2,32),("Level Offset",0,-1,1),("Brightness",1,0,3),("Smooth Source",0.3,0,1),("Lift",0,0,1),("Edge Amount",0.4,0,1),("Hue Shift (deg)",0,-180,180),("Saturation",1.2,0,3),("Blur Radius Scale",1,0,4),("Highlight Tint",0.2,0,1))),
("median","BCC Median","BCC Art Looks","Median-style painterly smoothing that preserves edges.",RESTORE,sp(("Radius Scale",1.2,0,4),("Edge Preserve",0.7,0,1),("Smoothing",0.85,0,1),("Detail",0.2,-2,2),("Brightness",1,0,3),("Lift",0,0,1),("Hue Shift (deg)",0,-180,180),("Saturation",1.1,0,3),("Highlight Tint",0.1,0,1),("Glow",0.2,0,3))),
("bump-map","BCC Bump Map","BCC Art Looks","Relights the image from its own luminance height field.",EDGE,sp(("Height Scale",2.2,0,8),("Surface Depth",1,0.1,4),("Light Height",0.8,0,3),("Ambient",0.45,0,2),("Diffuse",0.9,0,3),("Colorize",0.35,0,1),("Light Angle (deg)",0,-180,180),("Specular Power",24,1,128),("Specular Amount",0.5,0,3),("Hue Shift (deg)",0,-180,180))),
("harris-shutter","BCC+ Harris Shutter","BCC Art Looks","RGB channel separation from motion, Harris shutter style.",WARP,sp(("Radial Scale",0.6,-3,3),("Offset",0.2,-2,2),("Turbulence",0.3,0,3),("Channel Split",1.4,0,4),("Animation",1,0,3),("Edge Tint",0.3,0,1),("Hue Shift (deg)",0,-180,180),("Saturation",1.3,0,3),("Brightness",1,0,3),("Glow",0.5,0,3))),
("x-ray","BCC+ X-Ray","BCC Art Looks","Inverted blue X-ray look with edge emphasis.",GRADE,sp(("Exposure",1.2,0,4),("Contrast",1.35,0,3),("Gamma",1.1,0.2,3),("Lift",0.1,0,1),("Bone Intensity",1.3,0,3),("Tint Amount",0.9,0,1),("Hue Shift (deg)",0,-180,180),("Saturation",0.5,0,3),("Noise",0.3,0,2),("Glow",0.6,0,3))),
("motion-blur","BCC Motion Blur","BCC Blur","Directional motion blur with shutter controls.",BLURD,sp(("Blur Length Scale",1.6,0,5),("Blur Amount",0.9,0,1),("Saturation",1,0,3),("Brightness",1,0,3),("Curve",0.4,0,3),("Cross Blur",0.2,0,2),("Direction Offset (deg)",0,-180,180),("Shutter Bias",0.2,-1,1),("Hue Shift (deg)",0,-180,180),("Glow",0.3,0,3))),
("spiral-blur","BCC Spiral Blur","BCC Blur","Rotational spiral blur around a center point.",BLURD,sp(("Spiral Scale",1.4,0,5),("Blur Amount",0.9,0,1),("Saturation",1.1,0,3),("Brightness",1,0,3),("Twist",1.6,0,4),("Radial Mix",0.6,0,2),("Rotation Offset (deg)",0,-180,180),("Bias",0,-1,1),("Hue Shift (deg)",0,-180,180),("Glow",0.4,0,3))),
("pyramid-blur","BCC Pyramid Blur","BCC Blur","Multi-scale pyramid blur with smooth falloff.",BLURD,sp(("Blur Scale",1.8,0,5),("Blur Amount",0.85,0,1),("Saturation",1,0,3),("Brightness",1.02,0,3),("Falloff Curve",0.2,0,3),("Cross Mix",0.8,0,2),("Direction Offset (deg)",90,-180,180),("Bias",0,-1,1),("Hue Shift (deg)",0,-180,180),("Glow",0.35,0,3))),
("z-blur","BCC Z Blur","BCC Blur","Depth-style defocus driven by luminance distance.",BLURD,sp(("Blur Scale",1.5,0,5),("Blur Amount",0.8,0,1),("Saturation",1,0,3),("Brightness",1,0,3),("Focus Curve",0.8,0,3),("Depth Mix",0.7,0,2),("Direction Offset (deg)",0,-180,180),("Bias",0.1,-1,1),("Hue Shift (deg)",0,-180,180),("Glow",0.5,0,3))),
("color-balance","BCC Color Balance","BCC Color and Tone","Shadow, midtone and highlight colour balance.",GRADE,sp(("Exposure",1,0,4),("Contrast",1.05,0,3),("Gamma",1,0.2,3),("Lift",0,0,1),("Balance Intensity",1,0,3),("Tint Amount",0.45,0,1),("Hue Shift (deg)",10,-180,180),("Saturation",1.1,0,3),("Noise",0.1,0,2),("Glow",0.2,0,3))),
("colorize","BCC Colorize","BCC Color and Tone","Maps luminance through a two-colour ramp.",GRADE,sp(("Exposure",1.1,0,4),("Contrast",1.1,0,3),("Gamma",1,0.2,3),("Lift",0.02,0,1),("Ramp Intensity",1.2,0,3),("Colorize Amount",0.95,0,1),("Hue Shift (deg)",0,-180,180),("Saturation",1.2,0,3),("Noise",0.15,0,2),("Glow",0.3,0,3))),
("tritone","BCC Tritone","BCC Color and Tone","Three-tone colour mapping for shadows, mids and highlights.",GRADE,sp(("Exposure",1.05,0,4),("Contrast",1.08,0,3),("Gamma",1,0.2,3),("Lift",0.03,0,1),("Tone Intensity",1.15,0,3),("Tint Amount",0.8,0,1),("Hue Shift (deg)",-10,-180,180),("Saturation",1.15,0,3),("Noise",0.12,0,2),("Glow",0.25,0,3))),
("invert-solarize","BCC Invert Solarize","BCC Color and Tone","Solarization with threshold-based partial inversion.",POSTER,sp(("Levels",24,2,64),("Offset",0.2,-1,1),("Brightness",1.1,0,3),("Smooth Source",0.2,0,1),("Lift",0.05,0,1),("Edge Amount",0.5,0,1),("Hue Shift (deg)",40,-180,180),("Saturation",1.4,0,3),("Blur Scale",0.6,0,4),("Highlight Tint",0.5,0,1))),
("levels-gamma","BCC Levels Gamma","BCC Color and Tone","Levels and gamma correction with channel control.",GRADE,sp(("Exposure",1.15,0,4),("Contrast",1.12,0,3),("Gamma",0.92,0.2,3),("Lift",0.02,0,1),("Output Intensity",1,0,3),("Tint Amount",0.15,0,1),("Hue Shift (deg)",0,-180,180),("Saturation",1.05,0,3),("Noise",0.05,0,2),("Glow",0.15,0,3))),
("drop-shadow","BCC Drop Shadow","BCC Lights","Soft offset shadow generated from layer alpha and luma.",EDGE,sp(("Shadow Height",1.6,0,8),("Surface Depth",1,0.1,4),("Light Height",0.6,0,3),("Ambient",0.75,0,2),("Diffuse",0.55,0,3),("Shadow Colorize",0.55,0,1),("Light Angle (deg)",35,-180,180),("Specular Power",12,1,128),("Specular Amount",0.2,0,3),("Hue Shift (deg)",0,-180,180))),
("emboss","BCC Emboss","BCC Stylize","Embossed relief lighting from image gradients.",EDGE,sp(("Height Scale",2.8,0,8),("Surface Depth",0.8,0.1,4),("Light Height",1,0,3),("Ambient",0.35,0,2),("Diffuse",1.1,0,3),("Colorize",0.25,0,1),("Light Angle (deg)",-35,-180,180),("Specular Power",32,1,128),("Specular Amount",0.7,0,3),("Hue Shift (deg)",0,-180,180))),
("edge-lighting","BCC Edge Lighting","BCC Lights","Glowing light traced along image edges.",EDGE,sp(("Edge Height",3.2,0,8),("Surface Depth",0.6,0.1,4),("Light Height",1.2,0,3),("Ambient",0.25,0,2),("Diffuse",0.7,0,3),("Edge Colorize",0.85,0,1),("Light Angle (deg)",20,-180,180),("Specular Power",48,1,128),("Specular Amount",1.1,0,3),("Hue Shift (deg)",0,-180,180))),
("witness-protection","BCC Witness Protection","BCC Key and Blend","Pixelates and blurs a region to anonymise subjects.",POSTER,sp(("Block Levels",5,2,32),("Offset",0,-1,1),("Brightness",1,0,3),("Smooth Source",0.7,0,1),("Lift",0,0,1),("Edge Amount",0.15,0,1),("Hue Shift (deg)",0,-180,180),("Saturation",0.9,0,3),("Blur Scale",2.2,0,4),("Highlight Tint",0.1,0,1))),
("2d-particles","BCC 2D Particles","BCC Particles","Animated 2D particle field over the layer.",PARTICLE,sp(("Density",1.2,0,4),("Particle Size",1.2,0,4),("Brightness",1.1,0,3),("Fall Speed",1,0,4),("Drift Speed",0.7,0,4),("Sway",0.6,0,3),("Sway Amount",1,0,3),("Source Dim",0.9,0,2),("Hue Shift (deg)",0,-180,180),("Saturation",1.2,0,3))),
("snow","BCC Snow","BCC Particles","Falling snow with wind, size variation and glow.",PARTICLE,sp(("Snow Amount",1.4,0,4),("Flake Size",1.1,0,4),("Flake Brightness",1.3,0,3),("Fall Speed",0.8,0,4),("Wind",0.5,0,4),("Flutter",0.9,0,3),("Flutter Amount",1.2,0,3),("Source Dim",0.95,0,2),("Hue Shift (deg)",0,-180,180),("Saturation",1,0,3))),
("rain","BCC Rain","BCC Particles","Rain streaks with wind and splash-like highlights.",PARTICLE,sp(("Rain Amount",1.6,0,4),("Drop Size",0.7,0,4),("Drop Brightness",1,0,3),("Fall Speed",2.2,0,4),("Wind",1.1,0,4),("Streak",0.4,0,3),("Streak Amount",0.8,0,3),("Source Dim",0.85,0,2),("Hue Shift (deg)",0,-180,180),("Saturation",0.95,0,3))),
("denoise","BCC DeNoise","BCC Image Restoration","Edge-aware noise reduction. Shader approximation, no ML model.",RESTORE,sp(("Radius Scale",1,0,4),("Edge Preserve",0.85,0,1),("Denoise Amount",0.75,0,1),("Detail",0.15,-2,2),("Brightness",1,0,3),("Lift",0,0,1),("Hue Shift (deg)",0,-180,180),("Saturation",1,0,3),("Highlight Tint",0.05,0,1),("Glow",0.1,0,3))),
("magic-sharp","BCC Magic Sharp","BCC Image Restoration","Detail sharpening with halo suppression.",RESTORE,sp(("Radius Scale",0.7,0,4),("Edge Preserve",0.9,0,1),("Smoothing",0.25,0,1),("Sharpen Amount",1.1,-2,3),("Brightness",1,0,3),("Lift",0,0,1),("Hue Shift (deg)",0,-180,180),("Saturation",1.05,0,3),("Highlight Tint",0.1,0,1),("Glow",0.15,0,3))),
("uprez","BCC UpRez","BCC Image Restoration","Detail-enhancing upscale look. Shader approximation, no ML model.",RESTORE,sp(("Radius Scale",0.8,0,4),("Edge Preserve",0.92,0,1),("Smoothing",0.4,0,1),("Detail Enhance",0.8,-2,3),("Brightness",1.02,0,3),("Lift",0,0,1),("Hue Shift (deg)",0,-180,180),("Saturation",1.08,0,3),("Highlight Tint",0.12,0,1),("Glow",0.2,0,3))),
("beauty-studio","BCC Beauty Studio","BCC Image Restoration","Skin smoothing and glow retouch. No face detection; luma-guided.",RESTORE,sp(("Radius Scale",1.4,0,4),("Edge Preserve",0.75,0,1),("Skin Smooth",0.7,0,1),("Detail",0.1,-2,2),("Brightness",1.06,0,3),("Lift",0.02,0,1),("Hue Shift (deg)",5,-180,180),("Saturation",1.1,0,3),("Highlight Tint",0.35,0,1),("Glow",0.55,0,3))),
("lens-correction","BCC Lens Correction","BCC Lens","Barrel and pincushion lens distortion correction.",WARP,sp(("Distortion",-0.7,-3,3),("Zoom Offset",0.1,-2,2),("Turbulence",0.05,0,3),("Chromatic Split",0.5,0,4),("Animation",0.2,0,3),("Edge Tint",0.15,0,1),("Hue Shift (deg)",0,-180,180),("Saturation",1,0,3),("Brightness",1,0,3),("Glow",0.15,0,3))),
("fog","BCC+ Fog","BCC Optical Diffusion","Animated atmospheric fog with depth falloff.",OVERLAY,sp(("Fog Density",1.2,0,3),("Depth Falloff",0.8,0,3),("Fog Amount",0.75,0,1),("Diffusion Blur",1.2,0,4),("Drift X",1,0,4),("Drift Y",0.6,0,4),("Source Blur",0.25,0,1),("Highlight Glow",0.6,0,3),("Hue Shift (deg)",0,-180,180),("Saturation",0.9,0,3))),
("frost","BCC+ Frost","BCC Optical Diffusion","Frosted-glass diffusion with crystalline noise.",OVERLAY,sp(("Frost Density",1.4,0,3),("Crystal Depth",0.9,0,3),("Frost Amount",0.7,0,1),("Diffusion Blur",1.6,0,4),("Drift X",0.3,0,4),("Drift Y",0.2,0,4),("Source Blur",0.45,0,1),("Highlight Glow",0.8,0,3),("Hue Shift (deg)",0,-180,180),("Saturation",0.95,0,3))),
]

GX=[
("sketchify","Uni.Sketchify","Universe Stylize","Pencil-sketch stylization with paper tone and hatching.",EDGE,sp(("Stroke Height",3,0,8),("Paper Depth",0.7,0.1,4),("Light Height",1,0,3),("Ambient",0.55,0,2),("Diffuse",0.8,0,3),("Sketch Colorize",0.6,0,1),("Light Angle (deg)",-20,-180,180),("Specular Power",16,1,128),("Specular Amount",0.3,0,3),("Hue Shift (deg)",0,-180,180))),
("chromatown","Uni.ChromaTown","Universe Stylize","Chromatic streaks and warpy colour displacement.",WARP,sp(("Warp Scale",1.2,-3,3),("Offset",0.3,-2,2),("Turbulence",1.1,0,3),("Chromatic Split",2.2,0,4),("Animation",1.2,0,3),("Edge Tint",0.5,0,1),("Hue Shift (deg)",15,-180,180),("Saturation",1.5,0,3),("Brightness",1.05,0,3),("Glow",0.7,0,3))),
("box-bokeh","Uni.Box Bokeh","Universe Blur","Square and diamond shaped bokeh defocus.",BLURD,sp(("Bokeh Scale",1.8,0,5),("Blur Amount",0.9,0,1),("Saturation",1.1,0,3),("Brightness",1.05,0,3),("Shape Curve",1.2,0,3),("Cross Mix",1.2,0,2),("Rotation (deg)",45,-180,180),("Bias",0.2,-1,1),("Hue Shift (deg)",0,-180,180),("Glow",0.8,0,3))),
("stretch-transition","Uni.Stretch","Universe Transitions","Stretchy warp crossfade-style transition look.",TRANS,sp(("Progress",0.45,0,1),("Stretch Scale",1.4,0,4),("Travel",1.2,0,4),("Wave Frequency",1,0,4),("Animation",0.6,0,3),("Colour Wash",0.5,0,1),("Direction (deg)",0,-180,180),("Wave Amount",1,0,3),("Hue Shift (deg)",0,-180,180),("Saturation",1.1,0,3))),
("symbol-mapper","Uni.Symbol Mapper","Universe Stylize","ASCII-style symbol mosaic driven by brightness.",GEN,sp(("Symbol Scale",1.2,0,4),("Symbol Height",0.8,0,2),("Symbol Width",0.8,0,2),("Wave Amount",0.4,0,3),("Refresh Rate",0.6,0,4),("Wave Speed",0.5,0,4),("Wave Frequency",1,0,4),("Source Dim",0.55,0,2),("Symbol Brightness",1.2,0,3),("Bar Amount",0.3,0,3))),
("electrify","Uni.Electrify","Universe Stylize","Electric arcs and crackling energy over edges.",PARTICLE,sp(("Arc Density",1.5,0,4),("Arc Size",0.9,0,4),("Arc Brightness",1.6,0,3),("Fall Speed",1.4,0,4),("Drift Speed",1.2,0,4),("Crackle",1.6,0,3),("Crackle Amount",1.4,0,3),("Source Dim",0.8,0,2),("Hue Shift (deg)",0,-180,180),("Saturation",1.4,0,3))),
("line","Uni.Line","Universe Generators","Animated line patterns and contour strokes.",GEN,sp(("Line Scale",1,0,4),("Line Height",0.25,0,2),("Line Width",1.4,0,2),("Wave Amount",1,0,3),("Refresh Rate",0.8,0,4),("Wave Speed",1,0,4),("Wave Frequency",1.5,0,4),("Source Dim",0.7,0,2),("Line Brightness",1.2,0,3),("Bar Amount",0.7,0,3))),
("rgb-separation","Uni.RGB Separation","Universe Stylize","RGB channel separation with animated offsets.",WARP,sp(("Radial Scale",0.8,-3,3),("Offset",0.4,-2,2),("Turbulence",0.5,0,3),("Channel Split",2.6,0,4),("Animation",1,0,3),("Edge Tint",0.4,0,1),("Hue Shift (deg)",0,-180,180),("Saturation",1.35,0,3),("Brightness",1,0,3),("Glow",0.5,0,3))),
("hacker-text","Uni.Hacker Text","Universe Text","Matrix-style hacker text rain generator.",GEN,sp(("Text Scale",1.1,0,4),("Glyph Height",0.9,0,2),("Glyph Width",0.7,0,2),("Wave Amount",0.6,0,3),("Refresh Rate",1.6,0,4),("Rain Speed",1.4,0,4),("Wave Frequency",1,0,4),("Source Dim",0.45,0,2),("Glyph Brightness",1.5,0,3),("Bar Amount",0.4,0,3))),
("bokeh","Uni.Bokeh","Universe Blur","Soft circular bokeh defocus with highlight bloom.",BLURD,sp(("Bokeh Scale",1.6,0,5),("Blur Amount",0.85,0,1),("Saturation",1.05,0,3),("Brightness",1.04,0,3),("Shape Curve",0.6,0,3),("Cross Mix",0.9,0,2),("Rotation (deg)",0,-180,180),("Bias",0.15,-1,1),("Hue Shift (deg)",0,-180,180),("Glow",0.9,0,3))),
("chromatic-aberration","Uni.Chromatic Aberration","Universe Stylize","Lens chromatic aberration with radial falloff.",WARP,sp(("Radial Scale",1,-3,3),("Offset",0.15,-2,2),("Turbulence",0.1,0,3),("Channel Split",1.8,0,4),("Animation",0.4,0,3),("Edge Tint",0.25,0,1),("Hue Shift (deg)",0,-180,180),("Saturation",1.1,0,3),("Brightness",1,0,3),("Glow",0.35,0,3))),
("cube-transition","Uni.Cube Transition","Universe Transitions","Cube-rotation style transition warp.",TRANS,sp(("Progress",0.45,0,1),("Cube Scale",1.1,0,4),("Travel",1.4,0,4),("Wave Frequency",0.7,0,4),("Animation",0.5,0,3),("Colour Wash",0.4,0,1),("Direction (deg)",0,-180,180),("Wave Amount",0.7,0,3),("Hue Shift (deg)",0,-180,180),("Saturation",1.05,0,3))),
("dolly-zoom","Uni.Dolly Zoom","Universe Stylize","Vertigo dolly-zoom warp with radial stretch.",TRANS,sp(("Progress",0.5,0,1),("Zoom Scale",1.6,0,4),("Travel",0.6,0,4),("Wave Frequency",0.5,0,4),("Animation",0.8,0,3),("Colour Wash",0.25,0,1),("Direction (deg)",0,-180,180),("Wave Amount",0.5,0,3),("Hue Shift (deg)",0,-180,180),("Saturation",1.1,0,3))),
("film-frame","Uni.Film Frame","Universe Stylize","Film frame borders, sprockets and gate weave.",GEN,sp(("Frame Scale",0.7,0,4),("Sprocket Height",0.6,0,2),("Sprocket Width",0.5,0,2),("Weave Amount",0.5,0,3),("Refresh Rate",0.4,0,4),("Weave Speed",0.8,0,4),("Wave Frequency",0.8,0,4),("Source Dim",0.95,0,2),("Frame Brightness",0.8,0,3),("Bar Amount",1.2,0,3))),
("lomo","Uni.Lomo","Universe Stylize","Lomography look: saturated colour, vignette, light leaks.",GRADE,sp(("Exposure",1.15,0,4),("Contrast",1.25,0,3),("Gamma",0.95,0.2,3),("Lift",0.04,0,1),("Colour Intensity",1.3,0,3),("Tint Amount",0.5,0,1),("Hue Shift (deg)",10,-180,180),("Saturation",1.6,0,3),("Grain",0.5,0,2),("Glow",0.6,0,3))),
("misfire","Uni.MisFire","Universe Stylize","Analog misfire glitches, rolling bars and colour bursts.",OVERLAY,sp(("Glitch Density",1.5,0,3),("Depth Falloff",0.7,0,3),("Glitch Amount",0.65,0,1),("Diffusion Blur",0.8,0,4),("Drift X",1.6,0,4),("Drift Y",1.2,0,4),("Source Blur",0.2,0,1),("Highlight Glow",0.7,0,3),("Hue Shift (deg)",25,-180,180),("Saturation",1.4,0,3))),
("neon","Uni.Neon","Universe Stylize","Neon sign glow traced from image edges.",EDGE,sp(("Edge Height",3.6,0,8),("Surface Depth",0.5,0.1,4),("Light Height",1.3,0,3),("Ambient",0.18,0,2),("Diffuse",0.6,0,3),("Neon Colorize",0.95,0,1),("Light Angle (deg)",15,-180,180),("Specular Power",64,1,128),("Specular Amount",1.4,0,3),("Hue Shift (deg)",0,-180,180))),
("noir-moderne","Uni.Noir Moderne","Universe Stylize","Modern film-noir monochrome with hard contrast.",GRADE,sp(("Exposure",1.05,0,4),("Contrast",1.45,0,3),("Gamma",1.05,0.2,3),("Lift",0.02,0,1),("Tone Intensity",1.2,0,3),("Tint Amount",0.85,0,1),("Hue Shift (deg)",0,-180,180),("Saturation",0.15,0,3),("Grain",0.55,0,2),("Glow",0.35,0,3))),
("text-tile","Uni.Text Tile","Universe Text","Tiled text-pattern mosaic over the layer.",GEN,sp(("Tile Scale",1.3,0,4),("Tile Height",0.85,0,2),("Tile Width",0.85,0,2),("Wave Amount",0.5,0,3),("Refresh Rate",0.5,0,4),("Wave Speed",0.6,0,4),("Wave Frequency",1,0,4),("Source Dim",0.6,0,2),("Tile Brightness",1.1,0,3),("Bar Amount",0.35,0,3))),
("whip","Uni.Whip","Universe Transitions","Whip-pan motion blur transition.",TRANS,sp(("Progress",0.45,0,1),("Whip Scale",1.8,0,4),("Travel",2.2,0,4),("Wave Frequency",0.6,0,4),("Animation",0.7,0,3),("Colour Wash",0.3,0,1),("Direction (deg)",90,-180,180),("Wave Amount",0.8,0,3),("Hue Shift (deg)",0,-180,180),("Saturation",1.05,0,3))),
("real-lens-flares","Real Lens Flares","VFX Suite","Optical lens flare with ghosts, halo and streaks. Approximation.",OVERLAY,sp(("Flare Density",1.3,0,3),("Depth Falloff",0.6,0,3),("Flare Amount",0.7,0,1),("Diffusion Blur",1.4,0,4),("Drift X",0.7,0,4),("Drift Y",0.5,0,4),("Source Blur",0.15,0,1),("Highlight Glow",1.4,0,3),("Hue Shift (deg)",0,-180,180),("Saturation",1.2,0,3))),
("analog","Uni.Analog","Universe Stylize","Analog video degradation: chroma bleed and rolling noise.",OVERLAY,sp(("Noise Density",1.4,0,3),("Depth Falloff",0.8,0,3),("Analog Amount",0.7,0,1),("Diffusion Blur",1,0,4),("Drift X",1.2,0,4),("Drift Y",0.9,0,4),("Source Blur",0.35,0,1),("Highlight Glow",0.5,0,3),("Hue Shift (deg)",-15,-180,180),("Saturation",1.25,0,3))),
("aura","Uni.Aura","Universe Stylize","Soft coloured aura glow around bright areas.",OVERLAY,sp(("Aura Density",1.2,0,3),("Depth Falloff",0.7,0,3),("Aura Amount",0.65,0,1),("Diffusion Blur",1.8,0,4),("Drift X",0.5,0,4),("Drift Y",0.4,0,4),("Source Blur",0.3,0,1),("Highlight Glow",1.1,0,3),("Hue Shift (deg)",20,-180,180),("Saturation",1.3,0,3))),
("carousel","Uni.Carousel","Universe Transitions","Carousel spin transition warp.",TRANS,sp(("Progress",0.45,0,1),("Spin Scale",1.3,0,4),("Travel",1.1,0,4),("Wave Frequency",0.9,0,4),("Animation",0.6,0,3),("Colour Wash",0.35,0,1),("Direction (deg)",0,-180,180),("Wave Amount",0.9,0,3),("Hue Shift (deg)",0,-180,180),("Saturation",1.08,0,3))),
("channel-blur","Uni.Channel Blur","Universe Blur","Per-channel blur amounts for chromatic softness.",BLURD,sp(("Blur Scale",1.3,0,5),("Blur Amount",0.8,0,1),("Saturation",1.15,0,3),("Brightness",1,0,3),("Shape Curve",0.8,0,3),("Cross Mix",1.4,0,2),("Rotation (deg)",30,-180,180),("Bias",0.3,-1,1),("Hue Shift (deg)",0,-180,180),("Glow",0.55,0,3))),
("halation","Uni.Halation","Universe Stylize","Film halation: red-orange glow bleeding from highlights.",OVERLAY,sp(("Halation Density",1.25,0,3),("Depth Falloff",0.65,0,3),("Halation Amount",0.7,0,1),("Diffusion Blur",1.5,0,4),("Drift X",0.4,0,4),("Drift Y",0.3,0,4),("Source Blur",0.2,0,1),("Highlight Glow",1.2,0,3),("Hue Shift (deg)",-10,-180,180),("Saturation",1.15,0,3))),
("hud-components","Uni.HUD Components","Universe Generators","Sci-fi HUD brackets, grids and readouts generator.",GEN,sp(("HUD Scale",1,0,4),("Bracket Height",0.7,0,2),("Bracket Width",0.7,0,2),("Wave Amount",0.7,0,3),("Refresh Rate",0.9,0,4),("Wave Speed",0.8,0,4),("Wave Frequency",1.2,0,4),("Source Dim",0.75,0,2),("HUD Brightness",1.3,0,3),("Bar Amount",0.8,0,3))),
("lower-thirds","Uni.Lower Thirds","Universe Text","Animated lower-third bar and accent generator.",GEN,sp(("Bar Scale",0.8,0,4),("Bar Height",0.5,0,2),("Bar Width",1.6,0,2),("Wave Amount",0.4,0,3),("Refresh Rate",0.4,0,4),("Wave Speed",0.5,0,4),("Wave Frequency",0.7,0,4),("Source Dim",0.92,0,2),("Bar Brightness",1,0,3),("Accent Amount",1.1,0,3))),
("spotlight","Uni.Spotlight","Universe Stylize","Spotlight cone lighting with falloff and colour.",EDGE,sp(("Spot Height",2.4,0,8),("Surface Depth",0.9,0.1,4),("Light Height",1.4,0,3),("Ambient",0.3,0,2),("Diffuse",1.2,0,3),("Spot Colorize",0.5,0,1),("Light Angle (deg)",0,-180,180),("Specular Power",24,1,128),("Specular Amount",0.6,0,3),("Hue Shift (deg)",0,-180,180))),
("turbulence","Uni.Turbulence","Universe Stylize","Animated turbulence displacement warp.",WARP,sp(("Warp Scale",0.9,-3,3),("Offset",0.2,-2,2),("Turbulence",1.8,0,3),("Chromatic Split",0.8,0,4),("Animation",1.4,0,3),("Edge Tint",0.3,0,1),("Hue Shift (deg)",0,-180,180),("Saturation",1.1,0,3),("Brightness",1,0,3),("Glow",0.4,0,3))),
]

for slug,name,cat,summary,body,specs in CX:
    add("cx_missing",slug,name,cat,"Boris FX Continuum",summary,specs,body)
for slug,name,cat,summary,body,specs in GX:
    vendor="Maxon Red Giant VFX" if name=="Real Lens Flares" else "Maxon Red Giant Universe"
    add("gx_missing",slug,name,cat,vendor,summary,specs,body)

def main():
    import glob
    existing=set()
    for p in glob.glob(os.path.join(ROOT,"plugins","*","plugin.json"))+glob.glob(os.path.join(ROOT,"claude-src","*","*","plugin.json")):
        if "cx_missing" in p or "gx_missing" in p: continue
        m=json.load(open(p)); n=m["name"]; existing.add(n.get("en") if isinstance(n,dict) else n)
    only = sys.argv[1] if len(sys.argv)>1 else None
    for bundle,slug,manifest,passes in PLUGINS:
        if only and bundle!=only: continue
        assert manifest["name"]["en"] not in existing, manifest["name"]["en"]
        d=os.path.join(ROOT,"claude-src",bundle,slug); os.makedirs(d,exist_ok=True)
        json.dump(manifest,open(os.path.join(d,"plugin.json"),"w"),indent=1)
        for i,src in enumerate(passes,1):
            open(os.path.join(d,f"pass{i}.frag"),"w").write(SHARED+src)
    print(f"wrote {len(PLUGINS)} plugins")
if __name__=="__main__": main()
