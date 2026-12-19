#!/usr/bin/env python3
"""V3 extension framework for Sapphire plugins (sx_all + sx_missing).

Adds, after the existing original+finishing params:
  * Sapphire-common original controls (Mocha/matte/background section)
  * functional extension sections (Color / Detail / Glow / Texture /
    Animation / Alpha & Blend), each gated by a visible_if toggle
Total target 100-125 params (shader max 252). All extension params are
wired in a post pipeline wrapped around the existing final pass:
aurea_main -> sx_v3_core, new aurea_main applies sx_v3_post.
Neutral defaults: default look unchanged.
Idempotent: skips plugins already at version 5.0.0.
"""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION = "5.0.0"

def F(i,l,d,lo,hi,vis=None):
    p={"id":i,"type":"float","label":l,"default":d,"min":lo,"max":hi}
    if vis: p["visible_if"]={"param":vis,"equals":True}
    return p
def I(i,l,d,lo,hi,vis=None):
    p={"id":i,"type":"int","label":l,"default":d,"min":lo,"max":hi}
    if vis: p["visible_if"]={"param":vis,"equals":True}
    return p
def B(i,l,d=False):
    return {"id":i,"type":"bool","label":l,"default":d}
def E(i,l,opts,d=0,vis=None):
    p={"id":i,"type":"enum","label":l,"options":opts,"default":d}
    if vis: p["visible_if"]={"param":vis,"equals":True}
    return p
def C(i,l,d,vis=None):
    p={"id":i,"type":"color","label":l,"default":d}
    if vis: p["visible_if"]={"param":vis,"equals":True}
    return p
def L(i,l):
    return {"id":i,"type":"layerImage","label":l}

def v3_params(existing_ids):
    """Extension params, skipping ids that already exist."""
    P=[]
    # --- Sapphire-common original section (Mocha / matte / background) ---
    P += [B("v3ShowMask","Masking: Show Section",False),
          L("v3Matte","Masking: Matte Layer"),
          E("v3MatteUse","Masking: Matte Use",["Luminance","Alpha","Red","Green","Blue"],0,"v3ShowMask"),
          B("v3MatteInvert","Masking: Invert Matte",False),
          F("v3MochaOpacity","Masking: Mocha Opacity",1.0,0.0,1.0,"v3ShowMask"),
          E("v3CombineMasks","Masking: Combine Masks",["Union","Intersect","Mocha Only"],0,"v3ShowMask"),
          F("v3MatteFeather","Masking: Matte Feather (px)",0.0,0.0,100.0,"v3ShowMask"),
          F("v3MatteChoke","Masking: Matte Choke (px)",0.0,-50.0,50.0,"v3ShowMask"),
          L("v3Background","Background Layer"),
          F("v3BgBrightness","Background Brightness",1.0,0.0,4.0,"v3ShowMask"),
          F("v3BgOpacity","Background Opacity (%)",100.0,0.0,100.0,"v3ShowMask"),
          E("v3BgBlend","Background Blend",["Under Result","Over Result","Screen","Add"],0,"v3ShowMask")]
    # fix visible_if on bools above (need gating too)
    for p in P:
        if p["id"] in ("v3MatteInvert",):
            p["visible_if"]={"param":"v3ShowMask","equals":True}
    # --- Color extension ---
    P += [B("v3ShowColor","Color: Show Section",False),
          F("v3BlackPoint","Color: Black Point",0.0,-0.5,0.5,"v3ShowColor"),
          F("v3WhitePoint","Color: White Point",1.0,0.5,2.0,"v3ShowColor"),
          F("v3LiftR","Color: Lift Red",0.0,-0.5,0.5,"v3ShowColor"),
          F("v3LiftG","Color: Lift Green",0.0,-0.5,0.5,"v3ShowColor"),
          F("v3LiftB","Color: Lift Blue",0.0,-0.5,0.5,"v3ShowColor"),
          F("v3GainR","Color: Gain Red",1.0,0.0,4.0,"v3ShowColor"),
          F("v3GainG","Color: Gain Green",1.0,0.0,4.0,"v3ShowColor"),
          F("v3GainB","Color: Gain Blue",1.0,0.0,4.0,"v3ShowColor"),
          F("v3GammaR","Color: Gamma Red",1.0,0.1,4.0,"v3ShowColor"),
          F("v3GammaG","Color: Gamma Green",1.0,0.1,4.0,"v3ShowColor"),
          F("v3GammaB","Color: Gamma Blue",1.0,0.1,4.0,"v3ShowColor"),
          F("v3Vibrance","Color: Vibrance (%)",0.0,-100.0,200.0,"v3ShowColor"),
          C("v3ShadowTint","Color: Shadow Tint","#000000","v3ShowColor"),
          F("v3ShadowTintAmt","Color: Shadow Tint Amount (%)",0.0,0.0,100.0,"v3ShowColor"),
          C("v3HighTint","Color: Highlight Tint","#FFFFFF","v3ShowColor"),
          F("v3HighTintAmt","Color: Highlight Tint Amount (%)",0.0,0.0,100.0,"v3ShowColor"),
          F("v3MidContrast","Color: Midtone Contrast",1.0,0.0,3.0,"v3ShowColor"),
          F("v3SoftClip","Color: Soft Clip Knee",0.0,0.0,1.0,"v3ShowColor")]
    # --- Detail / glow / texture ---
    P += [B("v3ShowDetail","Detail: Show Section",False),
          F("v3Sharpen","Detail: Sharpen Amount (%)",0.0,0.0,300.0,"v3ShowDetail"),
          F("v3SharpenRadius","Detail: Sharpen Radius (px)",1.0,0.25,16.0,"v3ShowDetail"),
          F("v3Clarity","Detail: Clarity (%)",0.0,-100.0,200.0,"v3ShowDetail"),
          F("v3Texture","Detail: Texture Amount (%)",0.0,-100.0,200.0,"v3ShowDetail"),
          F("v3EdgeDarken","Detail: Edge Darken (%)",0.0,0.0,100.0,"v3ShowDetail"),
          F("v3EdgeLighten","Detail: Edge Lighten (%)",0.0,0.0,100.0,"v3ShowDetail"),
          F("v3GlowAmt","Glow: Amount (%)",0.0,0.0,300.0,"v3ShowDetail"),
          F("v3GlowThr","Glow: Threshold",0.7,0.0,2.0,"v3ShowDetail"),
          F("v3GlowRadius","Glow: Radius (px)",24.0,1.0,256.0,"v3ShowDetail"),
          C("v3GlowTint","Glow: Tint","#FFFFFF","v3ShowDetail"),
          F("v3Halation","Glow: Halation (%)",0.0,0.0,200.0,"v3ShowDetail"),
          F("v3ChromaFringe","Detail: Chromatic Fringe (px)",0.0,0.0,32.0,"v3ShowDetail")]
    # --- Texture / animation ---
    P += [B("v3ShowAnim","Animation: Show Section",False),
          F("v3GrainAmt","Texture: Grain Amount (%)",0.0,0.0,100.0,"v3ShowAnim"),
          F("v3GrainSize","Texture: Grain Size (px)",1.0,0.25,8.0,"v3ShowAnim"),
          F("v3GrainColor","Texture: Grain Colour (%)",0.0,0.0,100.0,"v3ShowAnim"),
          I("v3Seed","Texture: Seed",1,0,999,"v3ShowAnim"),
          F("v3Flicker","Animation: Flicker (%)",0.0,0.0,100.0,"v3ShowAnim"),
          F("v3FlickerSpeed","Animation: Flicker Speed (Hz)",8.0,0.1,60.0,"v3ShowAnim"),
          F("v3Pulse","Animation: Pulse Amount (%)",0.0,0.0,100.0,"v3ShowAnim"),
          F("v3PulseSpeed","Animation: Pulse Speed (Hz)",1.0,0.01,10.0,"v3ShowAnim"),
          F("v3PulsePhase","Animation: Pulse Phase (deg)",0.0,-360.0,360.0,"v3ShowAnim"),
          F("v3VigAmt","Texture: Vignette (%)",0.0,0.0,100.0,"v3ShowAnim"),
          F("v3VigRadius","Texture: Vignette Radius",0.75,0.1,2.0,"v3ShowAnim"),
          F("v3VigSoft","Texture: Vignette Softness",0.5,0.0,1.0,"v3ShowAnim")]
    # --- Alpha & blend ---
    P += [B("v3ShowAlpha","Alpha: Show Section",False),
          F("v3AlphaGain","Alpha: Gain",1.0,0.0,4.0,"v3ShowAlpha"),
          F("v3AlphaGamma","Alpha: Gamma",1.0,0.1,4.0,"v3ShowAlpha"),
          F("v3AlphaChoke","Alpha: Choke (px)",0.0,-32.0,32.0,"v3ShowAlpha"),
          F("v3PremultFix","Alpha: Premultiply Fix (%)",0.0,0.0,100.0,"v3ShowAlpha"),
          E("v3BlendMode","Blend: Mode",["Normal","Add","Multiply","Screen","Overlay","Soft Light","Hard Light","Darken","Lighten","Difference"],0,"v3ShowAlpha"),
          F("v3Mix","Blend: Mix With Source (%)",100.0,0.0,100.0,"v3ShowAlpha"),
          F("v3Opacity","Blend: Opacity (%)",100.0,0.0,100.0,"v3ShowAlpha")]
    return [p for p in P if p["id"] not in existing_ids]

V3_GLSL = r"""
// ---- V3 extension pipeline (own maths, neutral defaults) ----
float v3_lum(vec3 q_c){return dot(max(q_c,vec3(0.0)),vec3(0.2126,0.7152,0.0722));}
vec4 sx_v3_post(vec4 q_premul, vec2 q_uv){
    vec4 q_src_p = textureLod(aurea_source, q_uv, 0.0);
    vec3 q_src = q_src_p.a > 0.001 ? q_src_p.rgb / q_src_p.a : q_src_p.rgb;
    float q_a = q_premul.a;
    vec3 q_c = q_a > 0.001 ? q_premul.rgb / q_a : q_premul.rgb;
    // background layer composite
    if (v3Background_connected) {
        vec4 q_bg_p = textureLod(v3Background, q_uv, 0.0);
        vec3 q_bg = (q_bg_p.a > 0.001 ? q_bg_p.rgb / q_bg_p.a : q_bg_p.rgb) * v3BgBrightness;
        float q_bk = clamp(q_bg_p.a,0.0,1.0) * v3BgOpacity / 100.0;
        int q_bm = int(floor(v3BgBlend + 0.5));
        if (q_bm == 0) { q_c = mix(q_bg, q_c, clamp(q_a,0.0,1.0)); q_a = max(q_a, q_bk); }
        else if (q_bm == 1) { q_c = mix(q_c, q_bg, q_bk); q_a = max(q_a, q_bk); }
        else if (q_bm == 2) { q_c = 1.0 - (1.0 - clamp(q_c,0.0,1.0)) * (1.0 - clamp(q_bg,0.0,1.0) * q_bk); }
        else { q_c += q_bg * q_bk; }
    }
    // colour section
    q_c = (q_c - v3BlackPoint) / max(v3WhitePoint - v3BlackPoint, 0.01);
    q_c = max(q_c, vec3(0.0));
    q_c = pow(q_c, vec3(1.0/max(v3GammaR,0.05), 1.0/max(v3GammaG,0.05), 1.0/max(v3GammaB,0.05)));
    q_c = q_c * vec3(v3GainR, v3GainG, v3GainB) + vec3(v3LiftR, v3LiftG, v3LiftB);
    float q_l0 = v3_lum(q_c);
    float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    q_c = mix(vec3(q_l0), q_c, 1.0 + (v3Vibrance/100.0) * (1.0 - clamp(q_sat0,0.0,1.0)));
    float q_sh = pow(clamp(1.0 - q_l0, 0.0, 1.0), 2.0);
    float q_hi = pow(clamp(q_l0, 0.0, 1.0), 2.0);
    q_c = mix(q_c, v3ShadowTint.rgb * max(q_l0,0.05), q_sh * v3ShadowTintAmt/100.0);
    q_c = mix(q_c, v3HighTint.rgb * max(q_l0,0.05), q_hi * v3HighTintAmt/100.0);
    q_c = max((q_c - 0.18) * v3MidContrast + 0.18, vec3(0.0));
    if (v3SoftClip > 0.001) {
        float q_k = 1.0 - v3SoftClip * 0.5;
        q_c = mix(q_c, q_k + (q_c - q_k) / (1.0 + max(q_c - q_k, vec3(0.0))), step(vec3(q_k), q_c));
    }
    // detail from source high-pass
    if (abs(v3Sharpen) > 0.01 || abs(v3Clarity) > 0.01 || abs(v3Texture) > 0.01 || v3EdgeDarken > 0.01 || v3EdgeLighten > 0.01) {
        vec2 q_e = fx_uv(vec2(max(v3SharpenRadius, 0.25)));
        float q_c0 = v3_lum(q_src);
        float q_bl = 0.25 * (v3_lum(textureLod(aurea_source, q_uv+vec2(q_e.x,0.0),0.0).rgb)
                           + v3_lum(textureLod(aurea_source, q_uv-vec2(q_e.x,0.0),0.0).rgb)
                           + v3_lum(textureLod(aurea_source, q_uv+vec2(0.0,q_e.y),0.0).rgb)
                           + v3_lum(textureLod(aurea_source, q_uv-vec2(0.0,q_e.y),0.0).rgb));
        float q_hp = q_c0 - q_bl;
        q_c += q_hp * (v3Sharpen/100.0 + v3Texture/200.0);
        q_c += sign(q_hp) * sqrt(abs(q_hp)) * (v3Clarity/200.0) * 0.25;
        float q_edge = clamp(abs(q_hp) * 4.0, 0.0, 1.0);
        q_c *= 1.0 - q_edge * v3EdgeDarken/100.0 * 0.6;
        q_c += q_edge * v3EdgeLighten/100.0 * 0.35;
    }
    // glow / halation (screen-space, thresholded result, radial falloff approx
    // via 8-tap ring at radius)
    if (v3GlowAmt > 0.01 || v3Halation > 0.01) {
        vec3 q_glow = vec3(0.0);
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_ang = float(q_i) * 0.78539816;
            vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang)) * v3GlowRadius * 0.5);
            vec4 q_s = textureLod(aurea_source, q_uv + q_off, 0.0);
            vec3 q_sc = q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb;
            q_glow += max(q_sc - v3GlowThr, vec3(0.0));
        }
        q_glow /= 8.0;
        q_c += q_glow * v3GlowTint.rgb * (v3GlowAmt/100.0);
        q_c += q_glow * vec3(1.0, 0.25, 0.08) * (v3Halation/100.0);
    }
    if (v3ChromaFringe > 0.01) {
        vec2 q_dir = q_uv - 0.5;
        vec2 q_off = fx_uv(vec2(v3ChromaFringe)) * sign(q_dir + vec2(0.0001)) * length(q_dir) * 2.0;
        vec4 q_r = textureLod(aurea_source, q_uv + q_off, 0.0);
        vec4 q_b = textureLod(aurea_source, q_uv - q_off, 0.0);
        float q_k = clamp(v3ChromaFringe / 32.0, 0.0, 1.0);
        q_c.r = mix(q_c.r, q_r.a > 0.001 ? q_r.r/q_r.a : q_r.r, q_k);
        q_c.b = mix(q_c.b, q_b.a > 0.001 ? q_b.b/q_b.a : q_b.b, q_k);
    }
    // grain / flicker / pulse / vignette
    if (v3GrainAmt > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(v3GrainSize, 0.1));
        float q_t = floor(aurea.time.y);
        float q_g = fx_hash(q_gp + q_t * 0.37 + float(v3Seed) * 13.7) - 0.5;
        vec3 q_gc = vec3(fx_hash(q_gp + 91.7 + q_t*0.37), fx_hash(q_gp + 47.3 + q_t*0.37), fx_hash(q_gp + 23.9 + q_t*0.37)) - 0.5;
        q_c += mix(vec3(q_g), q_gc, v3GrainColor/100.0) * (v3GrainAmt/100.0) * 0.35;
    }
    if (v3Flicker > 0.01) {
        float q_f = fx_hash(vec2(floor(aurea.time.x * v3FlickerSpeed), float(v3Seed)));
        q_c *= 1.0 + (q_f - 0.5) * 2.0 * v3Flicker/100.0;
    }
    if (v3Pulse > 0.01) {
        float q_p = sin(aurea.time.x * v3PulseSpeed * 6.2831853 + v3PulsePhase * 0.0174533);
        q_c *= 1.0 + q_p * v3Pulse/200.0;
    }
    if (v3VigAmt > 0.01) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w,1.0), 1.0);
        float q_r = length(q_d) * 1.4142;
        float q_v = smoothstep(v3VigRadius, v3VigRadius - max(v3VigSoft,0.01), q_r);
        q_c *= mix(1.0, q_v, v3VigAmt/100.0);
    }
    // alpha tools
    q_a = pow(clamp(q_a * v3AlphaGain, 0.0, 1.0), 1.0/max(v3AlphaGamma,0.05));
    if (abs(v3AlphaChoke) > 0.01) {
        vec2 q_e = fx_uv(vec2(abs(v3AlphaChoke)));
        float q_na = 0.25 * (textureLod(aurea_source, q_uv+vec2(q_e.x,0.0),0.0).a
                           + textureLod(aurea_source, q_uv-vec2(q_e.x,0.0),0.0).a
                           + textureLod(aurea_source, q_uv+vec2(0.0,q_e.y),0.0).a
                           + textureLod(aurea_source, q_uv-vec2(0.0,q_e.y),0.0).a);
        q_a = v3AlphaChoke > 0.0 ? min(q_a, q_na + (1.0-q_na)*0.0 + q_a*0.0 + min(q_a,q_na)) : max(q_a, q_na);
        q_a = clamp(q_a, 0.0, 1.0);
    }
    if (v3PremultFix > 0.01) q_c = mix(q_c, q_c * max(q_a,0.001), v3PremultFix/100.0);
    // matte gating (mix result toward source outside matte)
    float q_mixk = v3Mix / 100.0;
    if (v3Matte_connected) {
        vec4 q_m = textureLod(v3Matte, q_uv, 0.0);
        int q_mu = int(floor(v3MatteUse + 0.5));
        float q_mv = q_mu==0 ? v3_lum(q_m.rgb) : q_mu==1 ? q_m.a : q_mu==2 ? q_m.r : q_mu==3 ? q_m.g : q_m.b;
        if (v3MatteInvert > 0.5) q_mv = 1.0 - q_mv;
        if (v3MatteFeather > 0.01 || abs(v3MatteChoke) > 0.01) {
            vec2 q_e = fx_uv(vec2(max(max(v3MatteFeather, abs(v3MatteChoke)), 0.5)));
            float q_avg = 0.25 * (textureLod(v3Matte, q_uv+vec2(q_e.x,0.0),0.0).a
                                + textureLod(v3Matte, q_uv-vec2(q_e.x,0.0),0.0).a
                                + textureLod(v3Matte, q_uv+vec2(0.0,q_e.y),0.0).a
                                + textureLod(v3Matte, q_uv-vec2(0.0,q_e.y),0.0).a);
            q_mv = mix(q_mv, q_avg, clamp(v3MatteFeather/100.0,0.0,1.0));
            q_mv = clamp(q_mv + v3MatteChoke/100.0, 0.0, 1.0);
        }
        int q_cm = int(floor(v3CombineMasks + 0.5));
        float q_gate = q_cm==0 ? q_mv : q_cm==1 ? q_mv*q_mv : q_cm==2 ? 1.0-q_mv : abs(q_mv-0.5)*2.0;
        q_mixk *= clamp(q_gate, 0.0, 1.0) * clamp(v3MochaOpacity, 0.0, 1.0);
    }
    // blend with source + opacity
    vec3 q_blended = fx_blend(max(q_src,vec3(0.0)), max(q_c,vec3(0.0)), v3BlendMode);
    vec3 q_rgb = mix(max(q_src,vec3(0.0)), q_blended, q_mixk);
    float q_out_a = mix(q_src_p.a, q_a, q_mixk) * v3Opacity/100.0;
    return vec4(max(q_rgb,vec3(0.0)) * q_out_a, q_out_a);
}
"""

def transform(plugin_dir, extra_params=None, extra_glsl=""):
    """Apply V3 extension to one plugin folder. Returns (name, nparams)."""
    d = Path(plugin_dir)
    m = json.loads((d/"plugin.json").read_text(encoding="utf-8"))
    if m.get("version") == VERSION:
        return m["name"]["en"], len(m["params"])
    existing = {p["id"] for p in m["params"]}
    add = []
    if extra_params:
        add += [p for p in extra_params if p["id"] not in existing]
        existing |= {p["id"] for p in add}
    add += v3_params(existing)
    m["params"] = m["params"] + add
    assert 80 <= len(m["params"]) <= 252, (d, len(m["params"]))
    # presets: extend sets with new defaults, keep 14
    defaults = {p["id"]: p["default"] for p in add if p["type"] not in ("layerImage","curve","gradient")}
    for preset in m["presets"]:
        for k, v in defaults.items():
            preset["set"].setdefault(k, v)
    assert len(m["presets"]) == 14 and all(p["set"] for p in m["presets"])
    m["version"] = VERSION
    # wrap final pass
    final = m["passes"][-1]["shader"]
    glsl = (d/final).read_text(encoding="utf-8")
    glsl, n = re.subn(r"vec4 aurea_main\(vec2 (\w+)\)", r"vec4 sx_v3_core(vec2 \1)", glsl, count=1)
    assert n == 1, d
    glsl += "\n" + extra_glsl + V3_GLSL + "\nvec4 aurea_main(vec2 uv){ return sx_v3_post(sx_v3_core(uv), uv); }\n"
    (d/final).write_text(glsl, encoding="utf-8")
    (d/"plugin.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    return m["name"]["en"], len(m["params"])
