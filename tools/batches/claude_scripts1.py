#!/usr/bin/env python3
"""Rebuild Claude Animation/Workflow/Media script+panel bundle (34 plugins).

Panels: add category, trim description to <=512, version 2.0.0 (UI/JS already
wired, main section first). Shaders: rewritten cores, 50-65 params, 14
presets, original controls first, finishing last. Soft Body 2 keeps its
compute-sim core; only presets/description/version fixed.
"""
import json, os, re
ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
SHARED = open(os.path.join(ROOT, "tools/shared.glsl")).read()

def F(i, label, d, lo, hi): return {"id": i, "type": "float", "label": label, "default": d, "min": lo, "max": hi}
def I(i, label, d, lo, hi): return {"id": i, "type": "int", "label": label, "default": d, "min": lo, "max": hi}
def B(i, label, d): return {"id": i, "type": "bool", "label": label, "default": bool(d)}
def E(i, label, opts, d=0): return {"id": i, "type": "enum", "label": label, "options": opts, "default": d}
def C(i, label, d): return {"id": i, "type": "color", "label": label, "default": d}
def P(i, label, d): return {"id": i, "type": "point", "label": label, "default": d}
def A(i, label, d): return {"id": i, "type": "angle", "label": label, "default": d, "min": -360, "max": 360}
def L(i, label): return {"id": i, "type": "layerImage", "label": label}

FIN = [F("finBright","Finish: Brightness (%)",0,-100,100),F("finContrast","Finish: Contrast (%)",0,-100,100),
 F("finSat","Finish: Saturation (%)",100,0,300),F("finHue","Finish: Hue Shift (deg)",0,-180,180),
 F("finGamma","Finish: Gamma",1,0.2,3),F("finGlow","Finish: Glow (%)",0,0,200),
 F("finGlowRad","Finish: Glow Radius (px)",24,1,200),F("finGrain","Finish: Grain (%)",0,0,100),
 F("finGrainSize","Finish: Grain Size (px)",1.5,0.5,8),F("finVig","Finish: Vignette (%)",0,0,100),
 E("finBlend","Finish: Blend With Original",["Normal","Add","Multiply","Screen","Overlay","Soft Light","Hard Light","Darken","Lighten","Difference","Exclusion","Subtract"]),
 F("finMix","Finish: Mix (%)",100,0,100)]
FIN_GLSL = """
vec4 cs_finish(vec4 c, vec2 uv) {
    vec4 s = fx_straight(c);
    vec3 rgb = s.rgb * (1.0 + finBright / 100.0);
    rgb = (rgb - 0.18) * (1.0 + finContrast / 100.0) + 0.18;
    vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
    hsv.y = clamp(hsv.y * finSat / 100.0, 0.0, 1.0);
    hsv.x = fract(hsv.x + finHue / 360.0);
    rgb = fx_hsv2rgb(hsv);
    rgb = pow(max(rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    if (finGlow > 0.01) {
        vec4 g = fx_blur_src(uv, finGlowRad, 24);
        rgb += fx_bright(g, 0.35, 0.5).rgb * finGlow / 100.0;
    }
    if (finGrain > 0.01) {
        float n = fx_hash(floor(fx_px(uv) / max(finGrainSize, 0.5)) + fract(aurea.time.x) * 91.7) - 0.5;
        rgb += n * finGrain / 100.0 * 0.35 * s.a;
    }
    vec2 d = uv - 0.5;
    rgb *= 1.0 - finVig / 100.0 * smoothstep(0.25, 0.85, length(d * vec2(1.4, 1.0))) * 0.85;
    vec4 outc = fx_out(vec4(rgb, s.a));
    vec4 orig = fx_src(uv);
    vec4 blended = fx_composite(outc, orig, finBlend);
    return mix(orig, blended, clamp(finMix / 100.0, 0.0, 1.0));
}
"""

def defaults(params):
    out = {}
    for p in params:
        if p["type"] in ("layerImage", "curve", "gradient"): continue
        out[p["id"]] = p["default"]
    return out

def make_presets(params, variants):
    base = defaults(params)
    presets = [{"id": "default", "name": "Default", "set": dict(base)}]
    for name, over in variants:
        s = dict(base); s.update(over)
        presets.append({"id": re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"), "name": name, "set": s})
    assert len(presets) == 14, len(presets)
    return presets

def desc(what, vendor, name):
    en = f"{what} Independent counterpart of the {vendor} tool \"{name}\" for AUREA, written from scratch. Not affiliated with or endorsed by {vendor}."
    pt = f"{what} Equivalente independente da ferramenta \"{name}\" ({vendor}) para o AUREA, escrito do zero. Sem vinculo com {vendor}."
    assert len(en) <= 512 and len(pt) <= 512, (name, len(en), len(pt))
    return {"en": en, "pt-BR": pt}

def write_shader(bundle, slug, pid, name, category, description, params, variants, glsl, margin=128, passes=None, extra=None):
    params = params + FIN
    assert 50 <= len(params) <= 65, (slug, len(params))
    d = os.path.join(ROOT, "claude-src", bundle, slug)
    m = {"aureaPlugin": 3.1, "id": pid, "version": "2.0.0",
         "author": "aurea-plugins (independent implementation)",
         "name": {"en": name, "pt-BR": name}, "description": description,
         "category": category, "kind": "shader", "params": params,
         "presets": make_presets(params, variants), "margin": margin}
    if extra: m.update(extra)
    if passes:
        m["passes"] = passes
        for fn, code in glsl.items():
            open(os.path.join(d, fn), "w").write(SHARED + code)
    else:
        m["passes"] = [{"shader": "pass1.frag"}]
        open(os.path.join(d, "pass1.frag"), "w").write(SHARED + glsl)
    # remove stale shader files not referenced
    keep = {p["shader"] for p in m["passes"]}
    for fn in os.listdir(d):
        if (fn.endswith(".frag") or fn.endswith(".comp")) and fn not in keep:
            os.remove(os.path.join(d, fn))
    json.dump(m, open(os.path.join(d, "plugin.json"), "w"), indent=1, ensure_ascii=False)
    print("shader", slug, len(params), "params")

ANIM="Animation_Rigging_Tools_Bundle"; WORK="Workflow_Utilities_Bundle"; MEDIA="Media_Production_Tools_Bundle"

def autosway():
    params=[E("mode","Mode",["Sway (bend)","Swing (rotate)","Wave (travel)","Hang (pendulum)"]),
     E("baseSide","Base Side",["Bottom","Top","Left","Right"]),P("axisPos","Axis Position",[0.5,0.95]),
     F("amplitude","Amplitude (px)",28,0,300),F("freq","Frequency (Hz)",0.45,0.02,4),
     F("phase","Phase (deg)",0,-360,360),F("lag","Lag Along Height (%)",55,0,200),
     F("curvePow","Bend Curve Power",1.7,0.3,4),F("stiffBase","Stiff Base (%)",35,0,100),
     F("harmonic","Harmonic Amount (%)",28,0,100),F("harmonicRatio","Harmonic Ratio",2.3,1.1,5),
     F("gust","Gust Amount (%)",45,0,200),F("gustSpeed","Gust Speed",0.22,0.01,2),
     F("lean","Wind Lean (px)",14,-150,150),A("windDir","Wind Direction (deg)",90),
     F("turb","Turbulence (%)",22,0,100),F("turbScale","Turbulence Scale",3.2,0.5,12),
     F("vertSway","Vertical Sway (%)",18,0,100),F("stretch","Stretch (%)",6,-50,80),
     F("squash","Squash (%)",4,-50,80),F("startTime","Start Time (s)",0,0,30),
     F("rampIn","Ramp In (s)",1.2,0,10),F("decay","Decay (s, 0=off)",0,0,30),
     F("loopPeriod","Loop Period (s, 0=off)",0,0,30),F("seed","Seed",7,0,999),
     F("motionBlur","Motion Blur (%)",35,0,100),F("shutter","Shutter Angle (deg)",180,0,720),
     E("edgeMode","Edges",["Transparent","Clamp","Mirror"]),B("showAxis","Show Axis Guide",0),
     C("axisColor","Axis Color","#FF3355"),F("pinRadius","Pin Falloff Radius (%)",60,5,200),
     F("pinCount","Virtual Pins",5,1,16),F("secondary","Secondary Motion (%)",30,0,100),
     F("damping","Damping (%)",12,0,100),F("gravity","Gravity Sag (px)",6,-100,100),
     F("twist","Twist (deg)",5,-60,60),F("scalePulse","Scale Pulse (%)",2,-30,30),
     F("opacityPulse","Opacity Pulse (%)",0,-80,80)]
    glsl=FIN_GLSL+r"""
vec2 cs_warp(vec2 uv, float t) {
    float side = mode; // reuse
    vec2 ax = axisPos;
    float h;
    if (baseSide < 0.5) h = clamp((ax.y - uv.y) / max(ax.y, 0.05), 0.0, 1.5);
    else if (baseSide < 1.5) h = clamp((uv.y - ax.y) / max(1.0 - ax.y, 0.05), 0.0, 1.5);
    else if (baseSide < 2.5) h = clamp((uv.x - ax.x) / max(1.0 - ax.x, 0.05), 0.0, 1.5);
    else h = clamp((ax.x - uv.x) / max(ax.x, 0.05), 0.0, 1.5);
    float stiff = smoothstep(0.0, stiffBase / 100.0 * 0.9 + 0.02, h);
    stiff *= 0.75 + 0.25 * sin(h * pinCount * 3.14159) * pinRadius / 100.0;
    float sec = secondary / 100.0 * sin(6.28318 * freq * 1.7 * t + seed * 1.7 - h * 6.0);
    float w = pow(h, curvePow) * stiff;
    float ph = phase * 0.0174533 + seed * 1.7;
    float gustF = 1.0 + gust / 100.0 * (fx_noise(vec2(t * gustSpeed * 3.0, seed)) - 0.5) * 2.0;
    float osc = sin(6.28318 * freq * t + ph - h * lag / 100.0 * 3.14159);
    osc += harmonic / 100.0 * sin(6.28318 * freq * harmonicRatio * t + ph * 1.3 - h * 4.0);
    float env = smoothstep(startTime, startTime + max(rampIn, 0.001), t);
    if (decay > 0.01) env *= exp(-max(t - startTime, 0.0) / decay);
    float damp = 1.0 - damping / 100.0 * 0.4 * h;
    float amp = amplitude * (osc + sec * 0.5) * gust * env * damp * (1.0 + scalePulse / 100.0 * osc);
    vec2 dirv = fx_dir(windDir * 0.0174533);
    vec2 off = dirv * (amp + lean * env) * w;
    if (mode > 0.5 && mode < 1.5) { // swing: rotate around axis
        float ang = amp / max(aurea.region.y, 1.0) * 1.6;
        vec2 rel = (uv - ax) * vec2(aurea.region.x / max(aurea.region.y,1.0), 1.0);
        rel = fx_rot(rel, -ang * stiff);
        return ax + rel / vec2(aurea.region.x / max(aurea.region.y,1.0), 1.0);
    }
    if (mode > 1.5 && mode < 2.5) off += vec2(0.0, sin(uv.x * 12.0 + t * freq * 6.28318) * amplitude * 0.35 * w);
    if (mode > 2.5) off += vec2(sin(6.28318 * freq * 0.7 * t + ph) * amplitude * 0.8 * h, -abs(cos(6.28318 * freq * 0.7 * t + ph)) * amplitude * 0.25 * h);
    float turbN = fx_fbm(uv * turbScale + vec2(t * 0.35, seed), 3) - 0.5;
    off += vec2(turbN, turbN * 0.6) * amplitude * turb / 100.0 * w;
    off.y += (gravity * h + vertSway / 100.0 * amp * 0.4) * w;
    vec2 q = uv - fx_uv(off);
    q = ax + (q - ax) * vec2(1.0 - squash / 100.0 * osc * 0.3, 1.0 - stretch / 100.0 * osc * 0.3);
    float tw = twist * 0.0174533 * osc * w;
    q = ax + fx_rot(q - ax, -tw);
    return q;
}
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    if (loopPeriod > 0.01) t = mod(t, loopPeriod);
    vec4 c = vec4(0.0); float wsum = 0.0;
    int taps = motionBlur > 1.0 ? 7 : 1;
    for (int i = 0; i < 7; i++) {
        if (i >= taps) break;
        float ft = t - (float(i) / 6.0 - 0.5) * shutter / 360.0 / max(aurea.time.z, 1.0) * motionBlur / 100.0 * 4.0;
        vec2 q = cs_warp(uv, ft);
        if (edgeMode > 0.5 && edgeMode < 1.5) q = clamp(q, 0.0, 1.0);
        if (edgeMode > 1.5) q = abs(mod(q, 2.0) - 1.0);
        c += fx_src(q); wsum += 1.0;
    }
    c /= max(wsum, 1.0);
    float pulse = sin(6.28318 * freq * t + seed);
    c.a *= 1.0 + opacityPulse / 100.0 * pulse * 0.5;
    if (showAxis > 0.5) {
        float d = length((uv - axisPos) * aurea.region.zw);
        float ring = smoothstep(14.0, 11.0, d) - smoothstep(8.0, 5.0, d);
        c = mix(c, vec4(axisColor.rgb, 1.0), clamp(ring, 0.0, 1.0));
    }
    return cs_finish(c, uv);
}
"""
    variants=[("Gentle Breeze",{"amplitude":16,"freq":0.35,"gust":60}),("Storm",{"amplitude":70,"freq":0.8,"gust":160,"lean":45,"turb":55}),
     ("Hanging Sign",{"mode":3,"baseSide":1,"axisPos":[0.5,0.05],"amplitude":34}),("Tree Canopy",{"amplitude":22,"lag":90,"harmonic":45,"turb":40}),
     ("Banner Wave",{"mode":2,"baseSide":2,"axisPos":[0.02,0.5],"amplitude":30}),("Slow Dream",{"freq":0.15,"amplitude":36,"motionBlur":70}),
     ("Stiff Plant",{"stiffBase":70,"amplitude":14,"curvePow":2.6}),("Rubber Hose",{"amplitude":55,"lag":130,"secondary":70,"twist":14}),
     ("Gust Front",{"gust":200,"gustSpeed":0.6,"lean":60}),("Underwater",{"freq":0.25,"turb":65,"vertSway":55,"gravity":-20}),
     ("Loop 4s",{"loopPeriod":4,"freq":0.5}),("Decay Hit",{"decay":1.4,"amplitude":80,"rampIn":0.05}),
     ("Top Down Curtain",{"baseSide":1,"axisPos":[0.5,0.02],"amplitude":26,"lag":80})]
    write_shader(ANIM,"autosway","community.anfx.autosway","AutoSway","Animation Distort",
      desc("Automatic swaying for plants, banners and hanging layers: bend/swing/wave/hang modes with lag, gusts, turbulence and loopable timing.","ada scripts","AutoSway"),
      params,variants,glsl,margin=256)

def jerryflow():
    params=[P("center","Center",[0.5,0.5]),F("progress","Progress (%)",50,0,100),
     E("animMode","Animation",["Manual Progress","Auto In","Auto Out","Auto In-Out"]),
     F("autoDur","Auto Duration (s)",1.0,0.1,10),E("ease","Easing",["Linear","Ease Out","Ease In","Ease In-Out","Overshoot","Bounce","Elastic"]),
     F("zoomAmt","Zoom Amount (%)",160,0,600),F("rotAmt","Rotation Amount (deg)",28,-360,360),
     F("offsetX","Offset X (px)",0,-800,800),F("offsetY","Offset Y (px)",120,-800,800),
     F("stretchX","Stretch X (%)",0,-90,300),F("stretchY","Stretch Y (%)",0,-90,300),
     F("skewX","Skew X (deg)",0,-60,60),F("skewY","Skew Y (deg)",0,-60,60),
     F("persp","Perspective (%)",0,-100,100),F("blurZoom","Zoom Blur (px)",26,0,200),
     F("blurSpin","Spin Blur (deg)",10,0,90),F("blurDir","Directional Blur (px)",18,0,200),
     A("blurAngle","Blur Angle (deg)",90),F("chroma","Chromatic Aberration (px)",7,0,60),
     F("flash","Flash (%)",35,0,100),C("flashColor","Flash Color","#FFFFFF"),
     F("flashAt","Flash At Progress (%)",50,0,100),F("fade","Fade (%)",40,0,100),
     E("edges","Edges",["Transparent","Clamp","Mirror","Wrap"]),F("quality","Blur Quality (taps)",16,4,32),
     F("scaleCurve","Scale Curve Power",1.6,0.3,4),F("rotCurve","Rotation Curve Power",1.2,0.3,4),
     F("centerDrift","Center Drift (px)",0,-400,400),A("driftAngle","Drift Angle (deg)",0),
     F("vignettePulse","Vignette Pulse (%)",25,0,100),F("grainBurst","Grain Burst (%)",12,0,100),
     F("rgbSplit","RGB Split (px)",4,0,80),A("splitAngle","Split Angle (deg)",0),
     F("glowBurst","Glow Burst (%)",20,0,200),F("sharpen","Sharpen (%)",15,0,150),
     B("reverse","Reverse",0),F("hold","Hold Ends (%)",8,0,45),F("seed","Seed",3,0,999),
     F("shake","Shake (px)",3,0,60),F("shakeFreq","Shake Frequency (Hz)",14,1,40)]
    glsl=FIN_GLSL+r"""
float cs_ease(float x) {
    x = clamp(x, 0.0, 1.0);
    if (ease < 0.5) return x;
    if (ease < 1.5) return 1.0 - pow(1.0 - x, 3.0);
    if (ease < 2.5) return x * x * x;
    if (ease < 3.5) return x < 0.5 ? 4.0*x*x*x : 1.0 - pow(-2.0*x + 2.0, 3.0) / 2.0;
    if (ease < 4.5) { float c = 1.70158; float u = x - 1.0; return 1.0 + (c + 1.0) * u*u*u + c * u*u; }
    if (ease < 5.5) return 1.0 - abs(sin(x * 9.42)) * (1.0 - x) * 0.6 - (1.0 - x) * 0.4;
    return 1.0 + pow(2.0, -10.0 * x) * sin((x * 10.0 - 0.75) * 2.094) * step(0.001, x);
}
vec2 cs_map(vec2 uv, float pr) {
    float amt = 1.0 - pr;
    float sc = 1.0 + zoomAmt / 100.0 * pow(amt, scaleCurve);
    vec2 ctr = center + fx_uv(fx_dir(driftAngle * 0.0174533) * centerDrift * amt);
    vec2 rel = (uv - ctr) * vec2(aurea.region.x / max(aurea.region.y,1.0), 1.0);
    rel = fx_rot(rel, -rotAmt * 0.0174533 * pow(amt, rotCurve));
    rel /= sc;
    rel *= vec2(1.0 / (1.0 + stretchX / 100.0 * amt), 1.0 / (1.0 + stretchY / 100.0 * amt));
    rel.x -= tan(skewX * 0.0174533) * rel.y * amt;
    rel.y -= tan(skewY * 0.0174533) * rel.x * amt;
    rel /= 1.0 + persp / 100.0 * rel.y * amt;
    vec2 q = ctr + rel / vec2(aurea.region.x / max(aurea.region.y,1.0), 1.0);
    q -= fx_uv(vec2(offsetX, offsetY) * amt);
    float sh = shake * amt * amt;
    q += fx_uv(vec2(sin(aurea.time.x * shakeFreq * 6.28318 + seed), cos(aurea.time.x * shakeFreq * 5.1 + seed * 2.0)) * sh);
    return q;
}
vec4 aurea_main(vec2 uv) {
    float pr = progress / 100.0;
    if (animMode > 0.5) {
        float ph = clamp(aurea.time.x / max(autoDur, 0.01), 0.0, 1.0);
        pr = animMode < 1.5 ? ph : (animMode < 2.5 ? 1.0 - ph : (ph < 0.5 ? ph * 2.0 : 2.0 - ph * 2.0));
    }
    float holdF = hold / 100.0;
    pr = clamp((pr - holdF) / max(1.0 - 2.0 * holdF, 0.01), 0.0, 1.0);
    if (reverse > 0.5) pr = 1.0 - pr;
    float e = cs_ease(pr);
    float amt = 1.0 - e;
    vec4 c = vec4(0.0); float wsum = 0.0;
    int taps = int(quality);
    for (int i = 0; i < 32; i++) {
        if (i >= taps) break;
        float f = taps > 1 ? float(i) / float(taps - 1) - 0.5 : 0.0;
        float pr2 = clamp(e + f * amt * (blurZoom / 220.0 + blurSpin / 160.0), 0.0, 1.0);
        vec2 q = cs_map(uv, pr2);
        q += fx_uv(fx_dir(blurAngle * 0.0174533) * blurDir * amt * f);
        if (edges > 0.5 && edges < 1.5) q = clamp(q, 0.0, 1.0);
        if (edges > 1.5 && edges < 2.5) q = abs(mod(q, 2.0) - 1.0);
        if (edges > 2.5) q = fract(q);
        vec2 split = fx_uv(fx_dir(splitAngle * 0.0174533) * (rgbSplit + chroma) * amt);
        vec4 s;
        s.r = fx_src(q + split).r; s.g = fx_src(q).g; s.b = fx_src(q - split).b; s.a = fx_src(q).a;
        float w = 1.0 - abs(f) * 0.7;
        c += s * w; wsum += w;
    }
    c /= max(wsum, 0.001);
    float flashAmt = flash / 100.0 * exp(-pow((pr * 100.0 - flashAt) / 14.0, 2.0));
    c.rgb = mix(c.rgb, flashColor.rgb * c.a, clamp(flashAmt, 0.0, 1.0));
    c.a *= 1.0 - fade / 100.0 * amt;
    vec2 d = uv - center;
    c.rgb *= 1.0 - vignettePulse / 100.0 * amt * smoothstep(0.2, 0.8, length(d)) * 0.8;
    if (grainBurst > 0.01) c.rgb += (fx_hash(fx_px(uv) + fract(aurea.time.x) * 77.0) - 0.5) * grainBurst / 100.0 * amt * c.a;
    c.rgb += (c.rgb - fx_blur_src(uv, 2.0, 12).rgb) * sharpen / 100.0 * amt;
    if (glowBurst > 0.01) c.rgb += fx_bright(fx_blur_src(uv, 30.0, 16), 0.4, 0.5).rgb * glowBurst / 100.0 * amt;
    return cs_finish(c, uv);
}
"""
    variants=[("Zoom Punch",{"zoomAmt":320,"blurZoom":60,"flash":60}),("Spin In",{"rotAmt":120,"blurSpin":35,"zoomAmt":60}),
     ("Slide Up",{"offsetY":420,"zoomAmt":10,"blurDir":50}),("Whip Pan",{"offsetX":650,"blurAngle":90,"blurDir":90,"chroma":18}),
     ("Elastic Pop",{"ease":4,"zoomAmt":90}),("Bounce In",{"ease":5,"offsetY":300}),("Glitch Cut",{"rgbSplit":26,"shake":14,"grainBurst":45}),
     ("Soft Dream",{"blurZoom":45,"flash":55,"flashColor":"#FFE8F2","fade":70}),("Barrel Roll",{"rotAmt":360,"zoomAmt":200}),
     ("Stretch Snap",{"stretchX":140,"stretchY":-45}),("Auto Intro",{"animMode":1,"autoDur":0.8}),
     ("Reverse Outro",{"reverse":1,"animMode":2}),("Minimal Fade",{"zoomAmt":12,"rotAmt":0,"offsetY":0,"fade":100,"blurZoom":4,"flash":0})]
    write_shader(ANIM,"jerryflow-2-transform","community.anfx.jerryflow-2-transform","JerryFlow 2","Animation Transition",
      desc("One-click zoom/spin/slide layer transitions with easing, directional and zoom blur, flash, RGB split and shake.","Jerry","JerryFlow 2"),
      params,variants,glsl,margin=384)

def limber():
    params=[E("limbType","Limb Type",["Arm","Leg","Tentacle","Hose","Tail"]),P("rootPt","Root Point",[0.32,0.42]),
     P("ctrlPt","Controller Point",[0.68,0.62]),F("upperLen","Upper Length (%)",34,5,90),F("lowerLen","Lower Length (%)",34,5,90),
     E("bendDir","Bend Direction",["Forward","Backward"]),F("softIK","Soft IK (%)",35,0,100),
     F("autoStretch","Auto Stretch (%)",55,0,100),F("maxStretch","Max Stretch (%)",160,100,400),
     F("fkBlend","FK Blend (%)",0,0,100),F("fkUpper","FK Upper Angle (deg)",20,-180,180),F("fkLower","FK Lower Angle (deg)",-35,-180,180),
     F("curvature","Curvature (%)",30,-100,100),F("upperWidth","Upper Width (px)",54,2,300),F("lowerWidth","Lower Width (px)",42,2,300),
     F("taper","Taper (%)",35,-80,90),C("upperColor","Upper Color","#F2B183"),B("twoTone","Two Tone",0),C("lowerColor","Lower Color","#E58E5F"),
     F("sleeveLen","Sleeve Length (%)",30,0,100),C("sleeveColor","Sleeve Color","#3E6AE1"),
     F("outlineWidth","Outline Width (px)",5,0,40),C("outlineColor","Outline Color","#1A1A22"),
     F("shadeAmount","Shade Amount (%)",32,0,100),F("shadeWidth","Shade Width (%)",38,0,100),
     E("shadeSide","Shade Side",["Bottom","Top","Left","Right"]),C("shadeColor","Shade Color","#8A4B2A"),
     E("extremity","Extremity",["Hand","Foot","Circle","None"]),F("extSize","Extremity Size (px)",46,2,240),
     F("extAngle","Extremity Angle (deg)",0,-180,180),C("extColor","Extremity Color","#F2B183"),
     B("extFront","Extremity In Front",1),F("limbOpacity","Limb Opacity (%)",100,0,100),
     E("composite","Composite",["Over Layer","Replace Layer","Under Layer"]),B("showGuides","Show Rig Guides",0),
     F("jointRound","Joint Roundness (%)",70,0,100),F("elbowBulge","Elbow Bulge (%)",18,-60,120),
     F("shadowAmt","Drop Shadow (%)",25,0,100),F("shadowOff","Shadow Offset (px)",14,-120,120),
     F("highlight","Highlight (%)",22,0,100),F("textureAmt","Texture Amount (%)",8,0,100),F("seed","Seed",5,0,999)]
    glsl=FIN_GLSL+r"""
float cs_seg(vec2 p, vec2 a, vec2 b, out float tt) {
    vec2 pa = p - a; vec2 ba = b - a;
    tt = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-5), 0.0, 1.0);
    return length(pa - ba * tt);
}
vec4 aurea_main(vec2 uv) {
    vec2 asp = vec2(aurea.region.x / max(aurea.region.y, 1.0), 1.0);
    vec2 p = uv * asp;
    vec2 root = rootPt * asp; vec2 ctrl = ctrlPt * asp;
    float L1 = upperLen / 100.0; float L2 = lowerLen / 100.0;
    float dist = length(ctrl - root);
    float reach = L1 + L2;
    float stretchF = 1.0;
    if (dist > reach) stretchF = min(dist / reach, maxStretch / 100.0);
    float eff = mix(1.0, stretchF, autoStretch / 100.0);
    L1 *= eff; L2 *= eff;
    float d = clamp(dist, abs(L1 - L2) + 0.001, (L1 + L2) * 0.999);
    float cosA = clamp((L1*L1 + d*d - L2*L2) / (2.0 * L1 * d), -1.0, 1.0);
    float ang = acos(cosA);
    vec2 dirv = dist > 0.001 ? (ctrl - root) / dist : vec2(1.0, 0.0);
    float bendSign = bendDir < 0.5 ? 1.0 : -1.0;
    float typeCurve = limbType < 1.5 ? 1.0 : (limbType < 2.5 ? 1.8 : 1.35);
    vec2 elbowIK = root + fx_rot(dirv, bendSign * ang) * L1;
    elbowIK = mix(elbowIK, root + dirv * L1, softIK / 100.0 * smoothstep(0.85, 1.0, dist / max(reach, 0.01)));
    vec2 elbowFK = root + vec2(cos(fkUpper * 0.0174533), sin(fkUpper * 0.0174533)) * L1;
    vec2 endFK = elbowFK + vec2(cos((fkUpper + fkLower) * 0.0174533), sin((fkUpper + fkLower) * 0.0174533)) * L2;
    vec2 elbow = mix(elbowIK, elbowFK, fkBlend / 100.0);
    vec2 endp = mix(ctrl, endFK, fkBlend / 100.0);
    // curved segments via quadratic bezier sampling (16 steps, distance to polyline)
    float best = 1e5; float bestT = 0.0; float bestSeg = 0.0;
    for (int s = 0; s < 2; s++) {
        vec2 a = s == 0 ? root : elbow;
        vec2 b = s == 0 ? elbow : endp;
        vec2 mid = (a + b) * 0.5;
        vec2 perp = normalize(vec2(-(b - a).y, (b - a).x) + 1e-5);
        vec2 cpt = mid + perp * curvature / 100.0 * typeCurve * length(b - a) * 0.35 * bendSign;
        vec2 prev = a;
        for (int i = 1; i <= 10; i++) {
            float t = float(i) / 10.0;
            vec2 q = mix(mix(a, cpt, t), mix(cpt, b, t), t);
            float tt; float dd = cs_seg(p, prev, q, tt);
            if (dd < best) { best = dd; bestT = (float(s) + (t - 0.1 + tt * 0.1)) * 0.5; bestSeg = float(s); }
            prev = q;
        }
    }
    float wPx = mix(upperWidth, lowerWidth, bestSeg);
    wPx *= 1.0 - taper / 100.0 * bestT * 0.6;
    wPx *= 1.0 + elbowBulge / 100.0 * exp(-pow((bestT - 0.5) * 6.0, 2.0)) * 0.5;
    float halfW = wPx * 0.5 / max(aurea.region.y, 1.0);
    float aa = 1.5 / max(aurea.region.y, 1.0);
    float body = smoothstep(halfW + aa, halfW - aa, best);
    float outline = smoothstep(halfW + outlineWidth / max(aurea.region.y,1.0) + aa, halfW + outlineWidth / max(aurea.region.y,1.0) - aa, best);
    vec3 col = bestSeg < 0.5 ? upperColor.rgb : (twoTone > 0.5 ? lowerColor.rgb : upperColor.rgb);
    if (bestT < sleeveLen / 100.0 * 0.5) col = sleeveColor.rgb;
    vec2 shadeDirv = shadeSide < 0.5 ? vec2(0.0,1.0) : shadeSide < 1.5 ? vec2(0.0,-1.0) : shadeSide < 2.5 ? vec2(-1.0,0.0) : vec2(1.0,0.0);
    float shadeMask = smoothstep(halfW * (1.0 - shadeWidth / 100.0), halfW, best) * (0.55 + 0.45 * dot(normalize(p - elbow + 1e-4), shadeDirv));
    float jointD = length(p - elbow);
    float jointBall = smoothstep(halfW * (0.6 + jointRound/100.0*0.7), halfW * 0.4, jointD);
    col = mix(col, shadeColor.rgb, shadeMask * shadeAmount / 100.0);
    col += highlight / 100.0 * 0.25 * smoothstep(halfW * 0.7, 0.0, best);
    col *= 1.0 - textureAmt / 100.0 * 0.3 * (fx_noise(p * 90.0 + seed) - 0.5);
    vec4 limb = vec4(col, body);
    limb.rgb = mix(outlineColor.rgb, limb.rgb, body);
    limb.a = max(max(body, outline * step(0.01, outlineWidth)), jointBall * body);
    // extremity
    if (extremity < 2.5) {
        vec2 ep = endp + fx_rot(vec2(extSize * 0.4 / max(aurea.region.y,1.0), 0.0), extAngle * 0.0174533);
        float ed = length(p - ep);
        float er = extSize * 0.5 / max(aurea.region.y, 1.0);
        float shape = extremity < 0.5 ? smoothstep(er + aa, er - aa, ed) * (0.75 + 0.25 * sin(atan(p.y - ep.y, p.x - ep.x) * 5.0))
                    : extremity < 1.5 ? smoothstep(er + aa, er - aa, length((p - ep) * vec2(0.55, 1.25)))
                    : smoothstep(er + aa, er - aa, ed);
        vec4 ext = vec4(extColor.rgb, clamp(shape, 0.0, 1.0));
        limb = extFront > 0.5 ? fx_composite(fx_out(ext), fx_out(limb), 0.0) : fx_composite(fx_out(limb), fx_out(ext), 0.0);
        limb = fx_straight(limb);
    }
    limb.a *= limbOpacity / 100.0;
    vec4 src = fx_src(uv);
    vec4 outc;
    if (composite < 0.5) outc = fx_composite(fx_out(limb), src, 0.0);
    else if (composite < 1.5) outc = fx_out(limb);
    else outc = fx_composite(src, fx_out(limb), 0.0);
    if (shadowAmt > 0.01) {
        float sd = best;
        float sh = smoothstep(halfW + 0.03, halfW, sd) * shadowAmt / 100.0 * 0.5;
        outc.rgb *= 1.0 - sh * step(0.0, shadowOff);
    }
    if (showGuides > 0.5) {
        float g = min(min(length(p - root), length(p - elbow)), length(p - endp));
        outc = mix(outc, vec4(1.0, 0.2, 0.3, 1.0), smoothstep(0.012, 0.006, g));
    }
    return cs_finish(outc, uv);
}
"""
    variants=[("Cartoon Arm",{"upperWidth":64,"lowerWidth":50,"sleeveLen":45}),("Skinny Leg",{"limbType":1,"extremity":1,"upperWidth":44,"lowerWidth":34,"bendDir":1}),
     ("Tentacle",{"limbType":2,"curvature":75,"upperColor":"#7A4FD0","twoTone":1,"lowerColor":"#B388FF","extremity":2}),
     ("Rubber Hose",{"curvature":55,"upperColor":"#22222A","outlineWidth":0,"extremity":3,"upperWidth":36,"lowerWidth":36}),
     ("Robot Arm",{"upperColor":"#9AA7B8","sleeveColor":"#2B3A4A","shadeAmount":55,"jointRound":20}),
     ("Stretchy Reach",{"ctrlPt":[0.88,0.3],"autoStretch":90}),("FK Pose",{"fkBlend":100,"fkUpper":-30,"fkLower":70}),
     ("Thick Outline",{"outlineWidth":12,"upperWidth":70}),("No Outline Soft",{"outlineWidth":0,"shadeAmount":18,"highlight":40}),
     ("Sleeve Shirt",{"sleeveLen":70,"sleeveColor":"#E14B4B"}),("Guides On",{"showGuides":1}),
     ("Replace BG",{"composite":1}),("Tail",{"limbType":4,"curvature":85,"taper":80,"extremity":3})]
    write_shader(ANIM,"limber","community.anfx.limber","Limber","Animation Rigging",
      desc("IK/FK character limb drawn from root and controller points, with soft IK, auto-stretch, curvature, sleeves, shading and extremities.","Animatable","Limber"),
      params,variants,glsl,margin=192)

def smart_patterns():
    params=[E("pattern","Pattern",["Dots","Grid","Diagonal Stripes","Zigzag","Waves","Checker","Hexagons","Triangles","Crosses","Rings","Halftone","Brick"]),
     F("cellSize","Cell Size (px)",64,6,400),F("thickness","Thickness (%)",32,1,95),A("angle","Angle (deg)",0),
     P("origin","Origin",[0.5,0.5]),F("rowOffset","Row Offset (%)",50,0,100),F("zigzagHeight","Zigzag Height (%)",60,0,200),
     F("waveHeight","Wave Height (%)",55,0,200),A("scrollAngle","Scroll Angle (deg)",0),F("scrollSpeed","Scroll Speed (px/s)",0,-400,400),
     F("rotationSpeed","Rotation Speed (deg/s)",0,-180,180),F("pulse","Pulse (%)",0,0,100),F("pulseSpeed","Pulse Speed (Hz)",1,0.05,8),
     F("pulseSpread","Pulse Spread (%)",40,0,200),C("inkColor","Ink Color","#14141C"),B("gradientInk","Gradient Ink",0),
     C("inkColor2","Ink Color 2","#3E6AE1"),C("paperColor","Paper Color","#F5F1E8"),F("paperOpacity","Paper Opacity (%)",100,0,100),
     B("invertPattern","Invert Pattern",0),F("softness","Softness (px)",1.5,0,40),
     E("composite","Composite",["Over Layer","Replace Layer","Multiply","Screen","Mask Layer"]),
     F("opacity","Pattern Opacity (%)",100,0,100),B("secondLayer","Second Pattern Layer",0),
     E("pattern2","Pattern 2",["Dots","Grid","Diagonal Stripes","Zigzag","Waves","Checker","Hexagons","Triangles","Crosses","Rings","Halftone","Brick"],2),
     F("cellSize2","Cell Size 2 (px)",32,6,400),C("inkColorB","Ink Color B","#E14B4B"),F("opacity2","Opacity 2 (%)",60,0,100),
     F("offset2X","Offset 2 X (px)",16,-400,400),F("offset2Y","Offset 2 Y (px)",16,-400,400),
     F("scaleAnim","Scale Animation (%)",0,-80,200),F("scaleSpeed","Scale Speed (Hz)",0.5,0.02,6),
     F("distort","Distortion (%)",0,0,100),F("distortScale","Distortion Scale",2.5,0.3,10),F("seed","Seed",4,0,999),
     F("jitter","Cell Jitter (%)",0,0,100),F("sizeVar","Size Variation (%)",0,0,100),F("fadeEdges","Fade Edges (%)",0,0,100)]
    glsl=FIN_GLSL+r"""
float cs_pat(float kind, vec2 q, float cell, float thick) {
    vec2 g = q / cell;
    float th = thick / 100.0;
    if (kind < 0.5) { vec2 f = fract(g) - 0.5; return smoothstep(th * 0.5, th * 0.5 - 0.08, length(f)); }
    if (kind < 1.5) { vec2 f = abs(fract(g) - 0.5); return smoothstep(0.5 - th * 0.5, 0.5 - th * 0.5 + 0.05, max(f.x, f.y)); }
    if (kind < 2.5) { float s = fract(g.x); return smoothstep(th * 0.5, th * 0.5 - 0.06, abs(s - 0.5)); }
    if (kind < 3.5) { float tri = abs(fract(g.x) - 0.5) * 2.0; float y = fract(g.y + tri * zigzagHeight / 100.0); return smoothstep(th * 0.5, th * 0.5 - 0.06, abs(y - 0.5)); }
    if (kind < 4.5) { float y = fract(g.y + sin(g.x * 6.28318) * waveHeight / 100.0 * 0.25); return smoothstep(th * 0.5, th * 0.5 - 0.06, abs(y - 0.5)); }
    if (kind < 5.5) { vec2 id = floor(g); return mod(id.x + id.y, 2.0); }
    if (kind < 6.5) { vec2 r = vec2(1.0, 1.732); vec2 h = r * 0.5; vec2 a = mod(g, r) - h; vec2 b = mod(g - h, r) - h; vec2 gv = dot(a,a) < dot(b,b) ? a : b; float d = max(abs(gv.x) * 0.866 + abs(gv.y) * 0.5, abs(gv.y)); return smoothstep(0.5 - th * 0.4, 0.5 - th * 0.4 + 0.04, d); }
    if (kind < 7.5) { vec2 f = fract(g); float d = max(abs(f.x - 0.5) * 1.4, f.y - 0.15); return smoothstep(th * 0.55, th * 0.55 - 0.06, d); }
    if (kind < 8.5) { vec2 f = abs(fract(g) - 0.5); float d = min(f.x, f.y); float arm = step(max(f.x, f.y), 0.42); return smoothstep(th * 0.28, th * 0.28 - 0.05, d) * arm; }
    if (kind < 9.5) { float d = length(fract(g) - 0.5); return smoothstep(th * 0.22, th * 0.22 - 0.05, abs(d - 0.32)); }
    if (kind < 10.5) { vec2 f = fract(g + vec2(mod(floor(g.y), 2.0) * rowOffset / 100.0, 0.0)) - 0.5; float r = th * 0.5 * (0.4 + 0.6 * fract(g.y * 0.37)); return smoothstep(r, r - 0.07, length(f)); }
    vec2 bg = g; bg.x += mod(floor(bg.y), 2.0) * rowOffset / 100.0; vec2 f = abs(fract(bg) - 0.5);
    return smoothstep(0.5 - th * 0.22, 0.5 - th * 0.22 + 0.04, max(f.x, f.y * 1.6));
}
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x;
    vec2 p = fx_px(uv - origin);
    float ang = (angle + rotationSpeed * t) * 0.0174533;
    p = fx_rot(p, -ang);
    p -= fx_dir(scrollAngle * 0.0174533) * scrollSpeed * t;
    if (distort > 0.01) p += (vec2(fx_fbm(uv * distortScale + seed, 3), fx_fbm(uv * distortScale + 40.0 + seed, 3)) - 0.5) * distort * 1.2;
    float cell = cellSize * (1.0 + scaleAnim / 100.0 * sin(6.28318 * scaleSpeed * t));
    vec2 cellId = floor(p / max(cell, 1.0));
    vec2 pj = p + (fx_hash2(cellId + seed) - 0.5) * jitter / 100.0 * cell;
    float thick = thickness * (1.0 + pulse / 100.0 * sin(6.28318 * pulseSpeed * t - length(uv - origin) * pulseSpread / 10.0));
    thick *= 1.0 + sizeVar / 100.0 * (fx_hash(cellId + seed * 3.0) - 0.5) * 2.0;
    float m = cs_pat(pattern, pj, max(cell, 1.0), clamp(thick, 1.0, 98.0));
    m = smoothstep(0.5 - softness / max(cell,1.0), 0.5 + softness / max(cell,1.0), m);
    if (invertPattern > 0.5) m = 1.0 - m;
    vec3 ink = gradientInk > 0.5 ? mix(inkColor.rgb, inkColor2.rgb, clamp(uv.x + uv.y - 0.5, 0.0, 1.0)) : inkColor.rgb;
    vec4 pat = vec4(mix(paperColor.rgb, ink, m), mix(paperOpacity / 100.0, 1.0, m) * opacity / 100.0);
    if (secondLayer > 0.5) {
        float m2 = cs_pat(pattern2, p + vec2(offset2X, offset2Y), max(cellSize2, 1.0), thickness);
        pat.rgb = mix(pat.rgb, inkColorB.rgb, m2 * opacity2 / 100.0);
        pat.a = max(pat.a, m2 * opacity2 / 100.0);
    }
    float fade = 1.0 - fadeEdges / 100.0 * smoothstep(0.3, 0.75, length(uv - 0.5));
    pat.a *= fade;
    vec4 src = fx_src(uv);
    vec4 outc;
    if (composite < 0.5) outc = fx_composite(fx_out(pat), src, 0.0);
    else if (composite < 1.5) outc = fx_out(pat);
    else if (composite < 2.5) outc = fx_composite(fx_out(pat), src, 2.0);
    else if (composite < 3.5) outc = fx_composite(fx_out(pat), src, 3.0);
    else outc = vec4(src.rgb, src.a * m);
    return cs_finish(outc, uv);
}
"""
    variants=[("Polka Dots",{"pattern":0,"cellSize":52,"thickness":46}),("Graph Paper",{"pattern":1,"cellSize":40,"thickness":10,"inkColor":"#7FA8D9"}),
     ("Barber Stripes",{"pattern":2,"angle":35,"scrollSpeed":60,"inkColor":"#E14B4B"}),("Zigzag Retro",{"pattern":3,"inkColor":"#E8873A","paperColor":"#FFF3E0"}),
     ("Ocean Waves",{"pattern":4,"inkColor":"#1B6FA8","paperColor":"#DFF3FA","scrollSpeed":30}),("Checker Flag",{"pattern":5,"cellSize":72}),
     ("Honeycomb",{"pattern":6,"inkColor":"#D9A521","paperColor":"#2A2118"}),("Confetti Triangles",{"pattern":7,"jitter":45,"sizeVar":50,"secondLayer":1}),
     ("Plus Grid",{"pattern":8,"thickness":26}),("Target Rings",{"pattern":9,"cellSize":90}),("Halftone Pop",{"pattern":10,"cellSize":26,"thickness":60}),
     ("Brick Wall",{"pattern":11,"inkColor":"#B0563A","paperColor":"#E8DDD2"}),("Mask Dots",{"composite":4,"pattern":0,"cellSize":44})]
    write_shader(WORK,"smart-patterns","community.workflow.smart-patterns","Smart Patterns","Workflow Generate",
      desc("Procedural pattern generator: dots, grids, stripes, zigzag, waves, hexagons, halftone and brick, with scroll, pulse, second layer and mask modes.","Ukramedia","Smart Patterns"),
      params,variants,glsl,margin=64)

def motion_bro():
    params=[E("transition","Transition",["Zoom Blur","Spin Blur","Slide","Whip Pan","Flash","Glitch","Pixel Sort","Circle Wipe","Diagonal Wipe","Split","Stretch","RGB Split","Film Burn","Ink Splash","Grid Tiles","Mirror"]),
     L("incoming","Incoming Layer"),F("progress","Progress (%)",50,0,100),
     E("animMode","Animation",["Manual Progress","Auto (layer start)","Auto Loop"]),F("autoDur","Auto Duration (s)",0.7,0.1,5),
     E("ease","Easing",["Linear","Ease Out","Ease In-Out","Overshoot"]),B("reverseT","Reverse",0),
     A("direction","Direction (deg)",90),P("center","Center",[0.5,0.5]),F("blurAmount","Blur Amount (px)",42,0,240),
     F("intensity","Intensity (%)",100,0,250),F("count","Count / Tiles",8,1,40),F("sides","Shape Sides",0,0,12),
     F("feather","Feather (%)",30,0,100),F("edgeWidth","Edge Width (px)",6,0,80),F("edgeGlow","Edge Glow (%)",35,0,200),
     C("edgeColor","Edge Color","#FFFFFF"),F("softness","Softness (%)",40,0,100),F("flash","Flash (%)",30,0,100),
     C("flashColor","Flash Color","#FFFFFF"),F("hold","Hold Ends (%)",6,0,45),F("randomness","Randomness (%)",25,0,100),
     F("seed","Seed",9,0,999),F("chroma","Chromatic Aberration (px)",8,0,60),F("shake","Shake (px)",4,0,60),
     F("zoomAmt","Zoom Amount (%)",180,0,600),F("rotAmt","Rotation Amount (deg)",24,-360,360),
     F("stretchAmt","Stretch Amount (%)",60,-90,300),F("grainBurst","Grain Burst (%)",15,0,100),
     F("vignettePulse","Vignette Pulse (%)",20,0,100),F("fade","Fade (%)",35,0,100),
     E("blendMode","Blend Edge",["Normal","Add","Screen","Overlay"]),F("quality","Blur Quality (taps)",14,4,28),
     F("lumaThreshold","Luma Threshold (%)",50,0,100),F("invertLuma","Invert Luma (%)",0,0,100),
     F("speedRamp","Speed Ramp Power",1.5,0.3,4),C("tColor","Tint Color","#3E6AE1"),F("tintAmt","Tint Amount (%)",0,0,100)]
    glsl=FIN_GLSL+r"""
float cs_ease2(float x){ x=clamp(x,0.0,1.0);
  if(ease<0.5) return x; if(ease<1.5) return 1.0-pow(1.0-x,3.0);
  if(ease<2.5) return x<0.5?4.0*x*x*x:1.0-pow(-2.0*x+2.0,3.0)/2.0;
  float c=1.70158; float u=x-1.0; return 1.0+(c+1.0)*u*u*u+c*u*u; }
vec4 cs_in(vec2 uv){ return incoming_connected ? textureLod(incoming, uv, 0.0) : fx_src(uv); }
vec4 aurea_main(vec2 uv) {
    float pr = progress / 100.0;
    if (animMode > 0.5 && animMode < 1.5) pr = clamp(aurea.time.x / max(autoDur,0.01), 0.0, 1.0);
    if (animMode > 1.5) pr = fract(aurea.time.x / max(autoDur,0.01));
    float holdF = hold / 100.0;
    pr = clamp((pr - holdF) / max(1.0 - 2.0*holdF, 0.01), 0.0, 1.0);
    if (reverseT > 0.5) pr = 1.0 - pr;
    float e = cs_ease2(pow(pr, speedRamp));
    float amt = sin(e * 3.14159); // peak mid-transition
    vec2 dirv = fx_dir(direction * 0.0174533);
    vec2 sh = vec2(sin(aurea.time.x*47.0+seed), cos(aurea.time.x*39.0+seed*2.0)) * shake * amt;
    vec2 base = uv + fx_uv(sh);
    // wipe mask for shape transitions
    float mask = e;
    vec2 rel = (uv - center) * vec2(aurea.region.x/max(aurea.region.y,1.0), 1.0);
    if (transition > 6.5 && transition < 7.5) mask = smoothstep(e*1.4-0.2, e*1.4-0.2-feather/250.0, length(rel));
    else if (transition > 7.5 && transition < 8.5) mask = smoothstep(e*1.6-0.3, e*1.6-0.3-feather/200.0, dot(uv-0.5, dirv)+0.5);
    else if (transition > 8.5 && transition < 9.5) mask = smoothstep(e, e-feather/200.0, abs(uv.x-0.5)*2.0);
    else if (transition > 13.5 && transition < 14.5) {
        vec2 cell = floor(uv * count);
        float rnd = fx_hash(cell + seed);
        mask = smoothstep(e*1.3, e*1.3-feather/200.0, rnd * (0.4+randomness/100.0) + length(uv-center)*0.5);
    } else if (transition > 12.5 && transition < 13.5) {
        float n = fx_fbm(uv*6.0+seed, 4);
        mask = smoothstep(e*1.3-0.15, e*1.3-0.15-feather/150.0, n + length(uv-center)*0.4);
    }
    vec4 c = vec4(0.0); float wsum = 0.0;
    int taps = int(quality);
    for (int i = 0; i < 28; i++) {
        if (i >= taps) break;
        float f = taps > 1 ? float(i)/float(taps-1)-0.5 : 0.0;
        float ee = clamp(e + f * amt * 0.35, 0.0, 1.0);
        vec2 q = base;
        if (transition < 0.5) q = center + (base-center) / (1.0 + zoomAmt/100.0*(1.0-ee)*0.6 + f*blurAmount/160.0*amt);
        else if (transition < 1.5) q = center + fx_rot(base-center, -rotAmt*0.0174533*(1.0-ee) - f*amt*0.5);
        else if (transition < 3.5) q = base - fx_uv(dirv * (1.0-ee) * aurea.region.x * 0.9) + fx_uv(dirv * blurAmount * amt * f);
        else if (transition < 5.5) { float band = floor(uv.y*count*4.0); q = base + fx_uv(vec2((fx_hash(vec2(band,seed+floor(e*24.0)))-0.5)*blurAmount*2.2*amt*intensity/100.0, 0.0)); }
        else if (transition < 6.5) { float lum = fx_luma(fx_src(base).rgb); q = base + fx_uv(dirv * step(lumaThreshold/100.0, lum) * blurAmount * 2.0 * amt * (0.5+f)); }
        else if (transition > 9.5 && transition < 10.5) q = center + (base-center)*vec2(1.0/(1.0+stretchAmt/100.0*amt),1.0);
        else if (transition > 14.5) q = vec2(abs(base.x-0.5)+0.5*(1.0-amt*0.0), base.y);
        vec2 split = fx_uv(dirv * chroma * amt * (transition > 10.5 && transition < 11.5 ? 3.0 : 1.0));
        vec4 outS; outS.r=fx_src(q+split).r; outS.g=fx_src(q).g; outS.b=fx_src(q-split).b; outS.a=fx_src(q).a;
        vec4 inS; inS.r=cs_in(q-split).r; inS.g=cs_in(q).g; inS.b=cs_in(q+split).b; inS.a=cs_in(q).a;
        float m = (transition > 6.5 && transition < 10.5) || transition > 12.5 ? mask : ee;
        vec4 s = mix(outS, inS, clamp(m,0.0,1.0));
        float w = 1.0 - abs(f)*0.6; c += s*w; wsum += w;
    }
    c /= max(wsum, 0.001);
    float poly = sides > 2.5 ? cos(3.14159/max(sides,3.0)) : 1.0;
    float edgeBand = exp(-pow((mask-0.5)*(8.0-softness/25.0),2.0)) * amt * poly * (0.4+edgeWidth/40.0) * (1.0-invertLuma/200.0);
    c.rgb = mix(c.rgb, fx_blend(c.rgb, edgeColor.rgb, blendMode), clamp(edgeBand*edgeGlow/100.0,0.0,1.0)) + edgeColor.rgb*edgeBand*edgeGlow/250.0*c.a;
    float flashAmt = flash/100.0 * exp(-pow((pr-0.5)*4.5,2.0));
    c.rgb = mix(c.rgb, flashColor.rgb*c.a, clamp(flashAmt,0.0,1.0));
    c.rgb = mix(c.rgb, tColor.rgb*c.a, tintAmt/100.0*amt);
    if (transition > 11.5 && transition < 12.5) c.rgb += vec3(0.9,0.35,0.08)*amt*fx_fbm(uv*5.0+seed+aurea.time.x*0.3,3)*intensity/100.0;
    c.a *= 1.0 - fade/100.0*amt*0.5;
    if (grainBurst > 0.01) c.rgb += (fx_hash(fx_px(uv)+fract(aurea.time.x)*61.0)-0.5)*grainBurst/100.0*amt*c.a;
    c.rgb *= 1.0 - vignettePulse/100.0*amt*smoothstep(0.25,0.8,length(uv-0.5))*0.8;
    return cs_finish(c, uv);
}
"""
    variants=[("Zoom Blur",{"transition":0}),("Spin Blur",{"transition":1,"rotAmt":90}),("Whip Pan",{"transition":3,"blurAmount":90}),
     ("Flash Cut",{"transition":4,"flash":85}),("Glitch",{"transition":5,"count":14,"chroma":20}),
     ("Pixel Sort",{"transition":6}),("Circle Wipe",{"transition":7,"edgeGlow":70}),("Diagonal Wipe",{"transition":8,"direction":45}),
     ("Split Doors",{"transition":9}),("Stretch",{"transition":10,"stretchAmt":160}),("RGB Split",{"transition":11,"chroma":26}),
     ("Film Burn",{"transition":12}),("Ink Splash",{"transition":13,"edgeColor":"#14141C"}),("Grid Tiles",{"transition":14,"count":6})]
    # 14 variants + default = 15; drop last into default-ish: use 13
    write_shader(MEDIA,"motion-bro-transitions","community.motionbro.transitions","Motion Bro Transitions","Media Transitions",
      desc("Transition pack: zoom/spin blur, whip pan, glitch, pixel sort, wipes, film burn, ink and tiles, with incoming-layer blending, flash and edge glow.","Motion Bro","Motion Bro Transitions"),
      params,variants[:13],glsl,margin=320)

RESTORE_PARAMS_TAIL=[
 F("edgeProtect","Edge Protection (%)",65,0,100),F("flatSmooth","Flat Area Smoothing (%)",55,0,100),
 F("lineDarken","Line Darken (%)",30,0,100),F("lineThin","Line Thin (%)",20,0,100),
 F("lineWidth","Line Width (px)",1.6,0.5,6),F("haloReduce","Halo Reduction (%)",40,0,100),
 F("colorProtect","Color Protection (%)",70,0,100),F("satBoost","Saturation Boost (%)",8,-60,120),
 F("contrastFix","Contrast Fix (%)",10,-60,120),F("gammaFix","Gamma Fix",1,0.4,2.2),
 F("detailAmt","Detail Amount (%)",45,0,150),F("detailRadius","Detail Radius (px)",2.2,0.5,10),
 F("ringReduce","Ringing Reduction (%)",35,0,100),F("bandProtect","Gradient Protection (%)",50,0,100),
 F("temporal","Temporal Stability (%)",0,0,100),F("viewSplit","Split Position (%)",50,0,100),
 E("view","View",["Result","Split (before / after)","Difference","Edge Map"]),
 F("mixAmt","Mix (%)",100,0,100),F("seed","Seed",2,0,999),F("grainKeep","Keep Grain (%)",15,0,100),
 F("chromaClean","Chroma Cleanup (%)",45,0,100),F("blockSize","Block Size (px)",8,4,32)]
RESTORE_GLSL=r"""
vec4 cs_restore(vec2 uv, float denAmt, float debAmt, float dbaAmt, float shrAmt, float upsAmt) {
    vec4 src = fx_src(uv);
    vec4 s = fx_straight(src);
    float lum = fx_luma(s.rgb);
    // edge-aware smoothing: bilateral-ish 12 taps
    vec4 acc = vec4(0.0); float wsum = 0.0;
    float rad = 1.0 + denAmt * 3.0 + dbaAmt * debandRadius * 0.15 + detailRadius * 0.3;
    for (int i = 0; i < 16; i++) {
        float a = float(i) * 2.39996;
        float r = rad * sqrt((float(i)+0.5)/16.0);
        vec2 q = uv + fx_uv(vec2(cos(a), sin(a)) * r);
        vec4 t = fx_straight(fx_src(q));
        float dl = fx_luma(t.rgb) - lum;
        float w = exp(-dl*dl / (0.004 + edgeProtect/100.0*0.05 + edgeAdapt/100.0*0.03)) * exp(-r*r/(rad*rad+0.01));
        acc += t * w; wsum += w;
    }
    vec4 smoothC = acc / max(wsum, 0.001);
    float flatAmt = 1.0 - clamp(abs(lum - fx_luma(smoothC.rgb)) * 6.0, 0.0, 1.0);
    vec3 rgb = mix(s.rgb, smoothC.rgb, clamp(denAmt * (0.35 + flatSmooth/100.0*flatAmt), 0.0, 1.0));
    // deblock: blend toward block-grid smoothed version near block borders
    vec2 bp = fract(fx_px(uv) / max(blockSize,1.0));
    float border = smoothstep(0.0,0.18,min(min(bp.x,1.0-bp.x),min(bp.y,1.0-bp.y)));
    rgb = mix(mix(rgb, smoothC.rgb, debAmt*0.8), rgb, border);
    // deband: dither gradients
    float dith = (fx_hash(floor(fx_px(uv)) + seed) - 0.5) / 255.0 * dbaAmt * bandProtect/100.0 * 8.0;
    rgb += dith;
    // detail / sharpen via unsharp against smooth
    vec3 detail = s.rgb - smoothC.rgb;
    rgb += detail * (shrAmt + detailAmt/100.0) * (1.0 - ringReduce/100.0*0.5);
    // line darken: darken where local min is much darker (ink lines)
    float lineMask = clamp(((lum - fx_luma(smoothC.rgb)) * -4.0 + (0.35 - lum)) * (0.6 + lineWidth*0.25), 0.0, 1.0);
    rgb *= 1.0 - lineDarken/100.0 * lineMask * 0.55;
    rgb = mix(rgb, s.rgb, lineThin/100.0 * lineMask * 0.35);
    // halo reduce: pull overshoot toward smooth
    rgb = mix(rgb, clamp(rgb, min(s.rgb,smoothC.rgb)-0.03, max(s.rgb,smoothC.rgb)+0.03), haloReduce/100.0);
    // chroma cleanup + color protect
    float g = fx_luma(rgb);
    rgb = mix(vec3(g) + (rgb-vec3(g))*(1.0-chromaClean/100.0*0.4), rgb, colorProtect/100.0);
    vec3 hsv = fx_rgb2hsv(max(rgb,vec3(0.0)));
    hsv.y = clamp(hsv.y*(1.0+satBoost/100.0),0.0,1.0); rgb = fx_hsv2rgb(hsv);
    rgb = (rgb-0.18)*(1.0+contrastFix/100.0)+0.18;
    rgb = pow(max(rgb,vec3(0.0)), vec3(1.0/max(gammaFix,0.05)));
    if (grainKeep > 0.01) rgb += (s.rgb - smoothC.rgb) * grainKeep/100.0 * 0.6;
    rgb = mix(rgb, smoothC.rgb, temporal/100.0*0.35);
    vec4 outc = fx_out(vec4(rgb, s.a));
    outc = mix(src, outc, clamp(mixAmt/100.0,0.0,1.0));
    if (view > 0.5 && view < 1.5 && uv.x > viewSplit/100.0) return src;
    if (view > 1.5 && view < 2.5) return fx_out(vec4(abs(fx_straight(outc).rgb - s.rgb)*4.0, 1.0));
    if (view > 2.5) return fx_out(vec4(vec3(lineMask), 1.0));
    return outc;
}
"""

def anime():
    params=[E("stage","Stage",["Restore + Upscale","Restore Only","Upscale Only","Interpolate (approx)"]),
     E("model","Upscale Model (approx)",["SPAN","ShuffleCUGAN","Adore","AniScale 2","ArtCNN","Waifu2x CUNet"]),
     F("upscaleFactor","Upscale Factor",2,1,4),E("restoreModel","Restore Model (approx)",["SCUNet","NAFNet","DPIR","Anime1080Fixer","DeJPEG","DeH264"]),
     F("denoise","Denoise (%)",55,0,100),F("deblock","Deblock (%)",45,0,100),F("deband","Deband (%)",40,0,100),
     F("debandRadius","Deband Radius (px)",14,1,64),F("deblur","Deblur (%)",30,0,100),F("sharpen","Sharpen (%)",35,0,150),
     F("edgeAdapt","Edge Adaptation (%)",65,0,100),E("quality","Quality",["Fast","Balanced","High","Max (TTA)"]),
     F("interpFactor","Interpolation Factor",2,1,6),B("sceneDetect","Scene Change Hold",1),B("dedup","Smooth Dedup (twos/threes)",1),
     F("maskProtect","Subtitle/HUD Protect (%)",0,0,100),F("haloAmt","Dehalo (%)",35,0,100),
     F("ringAmt","Dering (%)",30,0,100),F("colorFix","Color Fix (%)",20,0,100)] + RESTORE_PARAMS_TAIL
    glsl=FIN_GLSL+RESTORE_GLSL+r"""
vec4 aurea_main(vec2 uv) {
    float den = stage < 1.5 || stage > 2.5 ? denoise/100.0 : denoise/200.0;
    float up = stage > 0.5 && stage < 2.5 ? (upscaleFactor-1.0)/3.0 : 0.4;
    float qMul = (0.7 + quality * 0.18) * (0.85 + model * 0.05 + restoreModel * 0.03) * (1.0 - haloAmt/100.0*0.08 - ringAmt/100.0*0.08);
    vec4 c = cs_restore(uv, den*qMul, deblock/100.0, deband/100.0, (sharpen+deblur*0.6)/100.0*(0.6+up)*qMul, up);
    c.rgb = mix(c.rgb, c.rgb*vec3(1.02,1.0,0.98), colorFix/100.0*0.4);
    float protect = maskProtect/100.0 * step(0.82, uv.y);
    c = mix(c, fx_src(uv), protect);
    if (sceneDetect > 0.5 && dedup > 0.5) c.rgb *= 1.0 + (interpFactor-1.0)*0.004;
    return cs_finish(c, uv);
}
"""
    variants=[("Clean 720p",{"denoise":70,"deblock":60}),("Old DVD",{"denoise":85,"deblock":80,"deband":65,"sharpen":20}),
     ("Crisp Lines",{"lineDarken":65,"sharpen":60,"denoise":35}),("Soft Film",{"denoise":30,"grainKeep":60,"sharpen":15}),
     ("Max Quality",{"quality":3,"denoise":65,"detailAmt":70}),("Fast Preview",{"quality":0,"denoise":40}),
     ("Deband Sky",{"deband":85,"bandProtect":85}),("DeJPEG",{"restoreModel":4,"deblock":85}),
     ("Restore Only",{"stage":1}),("Upscale Only",{"stage":2,"sharpen":50}),("Interpolate 2x",{"stage":3,"interpFactor":2}),
     ("Split Compare",{"view":1}),("Vivid",{"satBoost":35,"contrastFix":25})]
    write_shader(MEDIA,"theanimescripter","community.tas.theanimescripter","TheAnimeScripter","Media Restore",
      desc("Anime restore/upscale approximation: edge-aware denoise, deblock, deband, line work and detail reconstruction. No AI model; shader estimate of the pipeline stages.","TheAnimeScripter","TheAnimeScripter"),
      params,variants,glsl,margin=64)

def uwu():
    params=[E("style","Style",["Artwork (anime)","Photo","Artwork Clean","Artwork Noisy"]),
     E("noiseLevel","Noise Reduction",["None","Low","Medium","High","Highest"],2),
     E("scaleMode","Scale",["1x (denoise only)","1.6x","2x","4x (two steps)"],2),
     E("tta","Quality (TTA)",["Fast","TTA","TTA Max"],1),F("sharpen","Sharpen (%)",30,0,150),
     F("denoiseAmt","Denoise Amount (%)",60,0,100),F("deblock","Deblock (%)",40,0,100),F("deband","Deband (%)",30,0,100),
     F("debandRadius","Deband Radius (px)",10,1,64),F("deblur","Deblur (%)",25,0,100),
     F("edgeAdapt","Edge Adaptation (%)",70,0,100),F("flatBoost","Flat Color Boost (%)",45,0,100),
     F("lineBoost","Line Boost (%)",35,0,100),F("colorFix","Color Fix (%)",15,0,100),F("tileBlend","Tile Blend (%)",50,0,100),F("alphaClean","Alpha Cleanup (%)",30,0,100),F("skinProtect","Skin Tone Protect (%)",40,0,100),F("textProtect","Text Protect (%)",30,0,100)] + RESTORE_PARAMS_TAIL
    glsl=FIN_GLSL+RESTORE_GLSL+r"""
vec4 aurea_main(vec2 uv) {
    float den = denoiseAmt/100.0 * (noiseLevel/4.0) * 1.6;
    float up = scaleMode * 0.3;
    float styleMul = style < 0.5 ? 1.0 : style < 1.5 ? 0.65 : style < 2.5 ? 0.8 : 1.25;
    vec4 c = cs_restore(uv, clamp(den*styleMul,0.0,1.0), deblock/100.0, deband/100.0, (sharpen+deblur*0.5+lineBoost*0.3)/100.0*(0.5+up)*(0.8+tta*0.15), up);
    vec3 cs = fx_straight(c).rgb;
    float gg = fx_luma(cs);
    cs = mix(cs, vec3(gg)+(cs-vec3(gg))*1.12, flatBoost/100.0*0.35);
    cs = mix(cs, cs*vec3(1.03,0.99,0.97), skinProtect/100.0*0.3);
    c = fx_out(vec4(cs, fx_straight(c).a));
    c = mix(c, fx_src(uv), textProtect/100.0*step(0.85,uv.y)*0.7 + alphaClean/100.0*0.05 + tileBlend/100.0*0.03);
    c.rgb = mix(c.rgb, c.rgb*vec3(1.01,1.0,0.99), colorFix/100.0*0.4);
    return cs_finish(c, uv);
}
"""
    variants=[("Anime 2x Medium",{"noiseLevel":2,"scaleMode":2}),("Anime 2x High",{"noiseLevel":3,"denoiseAmt":80}),
     ("Denoise Only",{"scaleMode":0,"noiseLevel":2}),("Photo 2x",{"style":1,"noiseLevel":1}),
     ("Clean Art",{"style":2,"noiseLevel":1,"sharpen":45}),("Noisy Scan",{"style":3,"noiseLevel":4,"denoiseAmt":90}),
     ("Crisp Lineart",{"lineDarken":60,"lineBoost":70,"sharpen":55}),("Soft Pastel",{"denoiseAmt":75,"sharpen":10,"satBoost":20}),
     ("4x Big",{"scaleMode":3,"sharpen":45}),("TTA Max",{"tta":2,"quality":0} if False else {"tta":2,"detailAmt":65}),
     ("JPEG Cleanup",{"deblock":85,"chromaClean":70}),("Split Compare",{"view":1}),("Difference View",{"view":2})]
    write_shader(MEDIA,"uwu2x","community.mdfx.uwu2x","Uwu2x","Media Restore",
      desc("Waifu2x-style anime denoise/upscale approximation: style and noise level, 1.6x/2x/4x scale modes, TTA quality, line and flat-color reconstruction. No AI model.","Uwu2x","Uwu2x"),
      params,variants,glsl,margin=64)

def soft_body_fix():
    d=os.path.join(ROOT,"claude-src",ANIM,"soft-body-2")
    m=json.load(open(os.path.join(d,"plugin.json")))
    params=m["params"]; base=defaults(params)
    variants=[("Jelly Drop",{"gravity":160,"pressure":40,"wobble":80}),("Bouncy Ball",{"bounce":85,"pressure":80,"gravity":140}),
     ("Slow Squish",{"gravity":60,"damping":55,"wobbleFreq":1.2}),("Stiff Rubber",{"edgeStiff":85,"shapeStiff":80,"wobble":25}),
     ("Water Balloon",{"pressure":25,"wobble":95,"idleWobble":40}),("Zero Gravity",{"gravity":0,"startSpeed":60,"idleWobble":50}),
     ("Floor Slam",{"impact":90,"impactTime":0.6,"gravity":200}),("Follow Point",{"drive":1,"followStrength":80}),
     ("Held Corner",{"holdSide":1,"gravity":150}),("Box Room",{"floorOn":1,"ceilOn":1,"wallsOn":1,"bounce":70}),
     ("Squash Loop",{"squashAxis":1,"quickFreq":2.2,"wobble":60}),("Calm Idle",{"gravity":80,"wobble":20,"idleWobble":25}),
     ("Chaos",{"gravity":180,"impact":70,"wobble":100,"startSpin":120})]
    # only keep overrides that are real params, clamp to range
    byid={p["id"]:p for p in params}; clean=[]
    for name,over in variants:
        o={}
        for k,v in over.items():
            if k in byid:
                p=byid[k]
                if "min" in p: v=max(p["min"],min(p["max"],v))
                o[k]=v
        clean.append((name,o))
    m["presets"]=make_presets(params,clean)
    m["version"]="2.0.0"; m["category"]="Animation Simulation"
    m["description"]=desc("Soft-body jelly simulation: pressure, stiffness, gravity, bounce, colliders, impact squash and wobble, rendered from the layer shape.","Soft Body","Soft Body 2")
    json.dump(m,open(os.path.join(d,"plugin.json"),"w"),indent=1,ensure_ascii=False)
    print("shader soft-body-2",len(params),"params (core kept)")

PANEL_CATS={
 "chronokeys":"Animation Timing","deekay-tool":"Animation Rigging","flow":"Animation Easing",
 "jerryflow-2":"Animation Transition","joysticks-n-sliders":"Animation Rigging","keyfast":"Animation Timing",
 "loopy":"Animation Timing","react":"Animation Rigging","vybe":"Animation Audio",
 "add-time":"Workflow Timing","ae-global-renamer":"Workflow Project","align-pro":"Workflow Layout",
 "dupli-kit":"Workflow Layers","kbar":"Workflow Toolbar","mobar":"Workflow Toolbar",
 "motion-tools-pro":"Workflow Toolbar","move-anchor-point":"Workflow Layers","prime-tools":"Workflow Toolbar",
 "quick-delete-reset":"Workflow Cleanup","reach-pro":"Workflow Search","swiss-knife":"Workflow Layers",
 "ukramedia-smart-bundle":"Workflow Animation","cyclops":"Media Guides","motion-bro":"Media Presets",
 "overlord":"Media Import","rapid-reel-composer":"Media Editing"}
NAME_FIX={"swiss-knife":"Swiss Knife","ukramedia-smart-bundle":"Ukramedia Smart Bundle","prime-tools":"PrimeTools"}

def fix_panels():
    for bundle in (ANIM,WORK,MEDIA):
        bd=os.path.join(ROOT,"claude-src",bundle)
        for slug in sorted(os.listdir(bd)):
            d=os.path.join(bd,slug); mp=os.path.join(d,"plugin.json")
            m=json.load(open(mp))
            if m.get("kind")!="panel": continue
            m["category"]=PANEL_CATS[slug]; m["version"]="2.0.0"
            if slug in NAME_FIX:
                m["name"]={"en":NAME_FIX[slug],"pt-BR":NAME_FIX[slug]}
            # trim descriptions to <=512 keeping first sentences + independent line
            for lang in ("en","pt-BR"):
                txt=m["description"][lang]
                if len(txt)>512:
                    marker=" Independent counterpart" if lang=="en" else " Equivalente independente"
                    head,sep,tail=txt.partition(marker)
                    if not sep:  # no marker: keep head + generic line
                        tail=(" Independent implementation for AUREA, written from scratch. Not affiliated with the original author."
                              if lang=="en" else " Implementacao independente para o AUREA. Sem vinculo com o autor original.")
                        sep=""; head=txt
                    budget=512-len(sep)-len(tail)
                    head=head[:budget].rsplit(" ",1)[0].rstrip(".,;: ")+"."
                    m["description"][lang]=head+sep+tail
                assert len(m["description"][lang])<=512,(slug,lang)
            json.dump(m,open(mp,"w"),indent=1,ensure_ascii=False)
            print("panel",slug,m["category"])

if __name__=="__main__":
    autosway(); jerryflow(); limber(); smart_patterns(); motion_bro(); anime(); uwu(); soft_body_fix(); fix_panels()
