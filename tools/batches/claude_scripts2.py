#!/usr/bin/env python3
"""Rebuild Claude scripts/extensions bundles (34 plugins) in place.

Fixes from docs/CLAUDE_AUDIT.md + user feedback: exact original searchable
names, panel categories, main action button at top, descriptions <=512,
shaders padded to 50-65 functional params (finishing/framing/background
sections LAST, implemented in a wrapper around the existing core pass),
14 presets with non-empty sets (Default = all defaults), version 1.1.0.
Idempotent: re-running does not double-wrap or duplicate params.
"""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
BUNDLES = ["Cut_n_Pack_CuttanaNir_2_Flex_Keystone_Liquids_Motion_Path_Pro",
           "ExpressCode_Karton_Textlab_Pro_Text_Animator_Suite_TextEvo_2",
           "Shake_Sauce_XOscillator_Pro_Camera3D_Toolkit_Pro_Bundle"]

# slug -> (exact name, category, main button label or None, one-line summary)
META = {
 "cutnpack": ("Cut'n'Pack","Scripts Layout","Cut","Cuts a layer by its masks (or grid/strips/shatter) into separate pieces under a parent null, then randomizes and animates them."),
 "cuttananir-2": ("CuttanaNir 2","Shape Text",None,"Write-on stroke reveal: breaks the layer alpha into ordered stroke bands that draw on with a pen tip, then fill."),
 "flex": ("Flex","Scripts Layout","Lay Out","Responsive flexbox-style layouts: selected layers realign in rows, columns or grids when sizes change."),
 "flowers-bloom": ("Flowers Bloom","Shape Generate",None,"Growing procedural flowers and bushes: stems, leaves, petals, wind sway and bloom timing."),
 "gridtrend": ("GridTrend","Scripts Layout","Build Grid From Selected","Builds trendy image grids from selected layers with gaps, lines, backgrounds, shuffle and animate-in."),
 "keyboardfx": ("keyboardFX","Shape Generate",None,"Customizable keyboard generator with typing animation, key labels, backlight and press glow."),
 "keyboardfx-typing": ("keyboardFX Typing","Scripts Generate","Type","Types text onto the keyboardFX effect key by key, or switches it to automatic typing."),
 "keystone": ("Keystone","Scripts Keyframes","Stagger","Keyframe alignment and staggering: offset, sort, link and distribute keys across layers in one click."),
 "liquids": ("Liquids","Shape Simulation",None,"Liquid in a container: fill level, waves, slosh, foam, bubbles, caustics and a pouring stream."),
 "mazefx": ("MazeFX","Shape Generate",None,"Procedural mazes (several algorithms) with reveal animation and an animated solution path."),
 "moire": ("Moiré","Shape Stylize",None,"Camera-filming-a-screen moire: interference bands, colour split, crosshatch and screen-door grid."),
 "motion-path-pro": ("Motion Path Pro","Scripts Motion","Animate Along Path","Links layers to a mask motion path with a 0-100 progress slider, auto-orient, reverse and offsets."),
 "origami": ("Origami","Shape Transition",None,"Paper origami unfold transition: tiles fold open with perspective, shading and back-face colour."),
 "polka-dots-maker": ("Polka Dots Maker","Shape Generate",None,"Animated polka-dot patterns: shapes, halftone from the layer, waves, scroll and reveal order."),
 "splash": ("Splash","Shape Simulation",None,"Procedural liquid splash particles and blobs with gravity, bounce, gloss and trails."),
 "super-lines": ("Super Lines","Shape Generate",None,"Cartoon and abstract line animations: bursts, speed lines, rings and waves that draw on."),
 "expresscode": ("expressCode","Scripts Expressions","Apply To Selected","Expression library panel: browse, search, apply, read, save, import/export and bake expressions."),
 "karton": ("Karton","Text Text",None,"Responsive text box behind the text: padding, rounding, gradient, outline, shadow, typewriter reveal."),
 "text-animator-suite": ("Text Animator Suite","Text Text",None,"Per-character/word/line text animation with in/out timing, easing, wave, wiggle and random offsets."),
 "text-animator-suite-panel": ("Text Animator Suite Generator","Scripts Text","Apply To Selected","Preset generator panel for Text Animator Suite: apply, generate, save and time text animations."),
 "textevo-2": ("TextEvo 2","Text Text",None,"Delays text animation by letter, word or line with in/out easing, overshoot and motion blur."),
 "textevo-2-panel": ("TextEvo 2 Presets","Scripts Text","Apply To Selected","Preset panel for TextEvo 2: apply, time, save, import/export delayed text animations."),
 "textexploder": ("TextExploder","Scripts Text","Explode","Splits a text layer into characters, words or lines as separate layers, placement preserved."),
 "textflex": ("TextFlex","Text Text",None,"Breaks text animation by character, word or line without keyframes: in/out styles and timing."),
 "textflex-panel": ("TextFlex Presets","Scripts Text","Apply To Selected","Preset panel for TextFlex: apply, time, save, import/export text animations."),
 "textlab-pro": ("Textlab Pro","Scripts Text","Check","All-in-one text toolkit: safe-zone checks, batch fixes, styling and per-character colour."),
 "textlab-pro-color": ("Textlab Pro Color","Text Text",None,"Per-character/word/line colour styling: palettes, gradients, rainbow cycle and random colours."),
 "type-decorations": ("Type Decorations","Text Text",None,"Highlight, underline, strike and box decorations per word/line with wipe timing and cursor."),
 "type-panel": ("Type","Scripts Text","Make Typewriter","Typewriter, counters, clocks, decode, highlights and text slicing from one panel."),
 "camera3d-toolkit-pro": ("Camera3D Toolkit Pro","Scripts Camera","Set Up Camera","One-click 3D camera rig: layer spacing, cinematic moves, shake, focus/DOF and target tracking."),
 "camera3d-toolkit-pro-depth-of-field": ("Camera3D Toolkit Pro Depth of Field","Camera3D Toolkit Pro",None,"Dynamic depth of field for the camera rig: focus distance/layer, bokeh shape and highlight boost."),
 "shake-sauce": ("Shake Sauce 2","Motion Distort",None,"Camera shake presets: handheld, impact, earthquake and more, with motion blur and edge handling."),
 "shake-sauce-panel": ("Shake Sauce 2 Presets","Scripts Camera","Apply To Selected","Preset panel for Shake Sauce 2: apply, save, import/export shakes and place hits on markers."),
 "xoscillator-pro": ("XOscillator Pro","Scripts Motion","Apply","Procedural oscillation expressions for position, scale, rotation, opacity and colour, multi-layer waves."),
}

def P(pid,label,typ,default,mn=None,mx=None,options=None):
    d={"id":pid,"type":typ,"label":label,"default":default}
    if mn is not None: d["min"]=mn
    if mx is not None: d["max"]=mx
    if options: d["options"]=options
    return d

# Finishing/framing/background params, appended LAST, in priority order.
EXTRA = [
 P("finMix","Finish: Mix (%)","float",100,0,100),
 P("finBright","Finish: Brightness","float",0,-1,1),
 P("finContrast","Finish: Contrast (%)","float",0,-100,200),
 P("finSat","Finish: Saturation (%)","float",0,-100,300),
 P("finOpacity","Finish: Opacity (%)","float",100,0,100),
 P("finHue","Finish: Hue Shift (deg)","float",0,-180,180),
 P("finGamma","Finish: Gamma","float",1,0.2,3),
 P("finTemp","Finish: Temperature","float",0,-1,1),
 P("finTint","Finish: Tint","float",0,-1,1),
 P("finBlack","Finish: Black Point","float",0,-0.5,0.5),
 P("finWhite","Finish: White Point","float",1,0.5,2),
 P("finFade","Finish: Fade (%)","float",0,0,100),
 P("finBloom","Finish: Highlight Bloom (%)","float",0,0,200),
 P("finBloomThresh","Finish: Bloom Threshold","float",0.7,0,1.5),
 P("finGrain","Finish: Grain (%)","float",0,0,100),
 P("finGrainSize","Finish: Grain Size (px)","float",1,0.5,8),
 P("finVig","Finish: Vignette (%)","float",0,0,100),
 P("finVigRad","Finish: Vignette Radius (%)","float",75,10,150),
 P("finChroma","Finish: Chromatic Shift (px)","float",0,0,20),
 P("finBlendAmt","Finish: Blend With Original (%)","float",0,0,100),
 P("frameScale","Frame: Scale (%)","float",100,10,400),
 P("frameX","Frame: Offset X (px)","float",0,-1000,1000),
 P("frameY","Frame: Offset Y (px)","float",0,-1000,1000),
 P("frameRot","Frame: Rotation (deg)","float",0,-180,180),
 P("frameMirror","Frame: Mirror","enum",0,options=["None","Horizontal","Vertical","Both"]),
 P("frameEdgeFade","Frame: Edge Fade (%)","float",0,0,50),
 P("frameCorner","Frame: Corner Radius (%)","float",0,0,50),
 P("frameSoft","Frame: Mask Softness (%)","float",0,0,20),
 P("bgColor","Background: Color","color","#000000"),
 P("bgOpacity","Background: Opacity (%)","float",0,0,100),
 P("shadowAmt","Shadow: Amount (%)","float",0,0,100),
 P("shadowX","Shadow: Offset X (px)","float",12,-200,200),
 P("shadowY","Shadow: Offset Y (px)","float",16,-200,200),
 P("shadowColor","Shadow: Color","color","#000000"),
]

WRAPPER = r"""
// ---- claude_scripts2 finishing wrapper (own maths) ----
vec3 fin_hue(vec3 c, float deg) {
    float a = radians(deg); float cs = cos(a); float sn = sin(a);
    mat3 m = mat3(0.299+0.701*cs+0.168*sn, 0.587-0.587*cs+0.330*sn, 0.114-0.114*cs-0.500*sn,
                  0.299-0.299*cs-0.328*sn, 0.587+0.413*cs+0.035*sn, 0.114-0.114*cs+0.292*sn,
                  0.299-0.300*cs+1.250*sn, 0.587-0.588*cs-1.050*sn, 0.114+0.886*cs-0.203*sn);
    return m * c;
}
vec4 aurea_main(vec2 uv) {
    vec2 fuv = uv;
    __FRAME__
    vec4 core = core_main(fuv);
    __CHROMA__
    vec4 c = aurea_unpremultiply(core);
    vec3 rgb = c.rgb;
    rgb = (rgb - finBlack) / max(finWhite - finBlack, 0.01);
    rgb = pow(max(rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    rgb = (rgb - 0.5) * (1.0 + finContrast * 0.01) + 0.5 + finBright;
    float lum = aurea_luma(max(rgb, vec3(0.0)));
    rgb = mix(vec3(lum), rgb, 1.0 + finSat * 0.01);
    rgb = fin_hue(rgb, finHue);
    rgb *= vec3(1.0 + finTemp * 0.15, 1.0 + finTint * 0.08, 1.0 - finTemp * 0.15);
    float bl = smoothstep(finBloomThresh, finBloomThresh + 0.4, lum);
    rgb += rgb * bl * finBloom * 0.01;
    rgb = mix(rgb, vec3(0.5), finFade * 0.005);
    float vig = smoothstep(finVigRad * 0.01, finVigRad * 0.01 + 0.45,
                           length((uv - 0.5) * vec2(1.15, 1.0)) * 1.6);
    rgb *= 1.0 - vig * finVig * 0.01;
    if (finGrain > 0.01) {
        vec2 gp = floor(uv * aurea.resolution.xy / max(finGrainSize, 0.5));
        float g = aurea_hash(gp + floor(aurea.time.x * 24.0)) - 0.5;
        rgb += g * finGrain * 0.004;
    }
    float alpha = clamp(c.a, 0.0, 1.0) * finOpacity * 0.01;
    __MASK__
    vec4 outc = aurea_premultiply(vec4(max(rgb, vec3(0.0)), alpha));
    __SHADOW_BG__
    vec4 orig = textureLod(aurea_source, uv, 0.0);
    outc = mix(outc, orig, finBlendAmt * 0.01);
    return mix(core, outc, finMix * 0.01);
}
"""
FRAME = r"""
    {
        vec2 p = fuv - 0.5;
        float ra = radians(frameRot);
        p = mat2(cos(ra), -sin(ra), sin(ra), cos(ra)) * p;
        p /= max(frameScale * 0.01, 0.01);
        p -= vec2(frameX, frameY) / max(aurea.region.zw, vec2(1.0));
        if (frameMirror > 0.5 && frameMirror < 1.5) p.x = -p.x;
        if (frameMirror > 1.5 && frameMirror < 2.5) p.y = -p.y;
        if (frameMirror > 2.5) p = -p;
        fuv = p + 0.5;
    }
"""
CHROMA = r"""
    if (finChroma > 0.01) {
        vec2 off = vec2(finChroma, 0.0) / max(aurea.region.zw, vec2(1.0));
        core.r = core_main(fuv + off).r;
        core.b = core_main(fuv - off).b;
    }
"""
MASK = r"""
    {
        vec2 d = abs(uv - 0.5) * 2.0;
        float ef = 1.0 - smoothstep(1.0 - frameEdgeFade * 0.02, 1.0, max(d.x, d.y));
        vec2 q = d - (1.0 - frameCorner * 0.01);
        float rd = length(max(q, vec2(0.0))) + min(max(q.x, q.y), 0.0);
        float cm = 1.0 - smoothstep(0.0, 0.02 + frameSoft * 0.01, rd - frameCorner * 0.01);
        alpha *= mix(1.0, ef, step(0.01, frameEdgeFade)) * mix(1.0, cm, step(0.01, frameCorner));
    }
"""
SHADOW_BG = r"""
    if (shadowAmt > 0.01) {
        vec2 soff = vec2(shadowX, shadowY) / max(aurea.region.zw, vec2(1.0));
        float sa = aurea_unpremultiply(core_main(fuv - soff)).a * shadowAmt * 0.01;
        vec4 sh = aurea_premultiply(vec4(shadowColor.rgb, clamp(sa, 0.0, 1.0)));
        outc = outc + sh * (1.0 - outc.a);
    }
    if (bgOpacity > 0.01) {
        vec4 bg = aurea_premultiply(vec4(bgColor.rgb, bgOpacity * 0.01));
        outc = outc + bg * (1.0 - outc.a);
    }
"""
# params that only exist if the corresponding block is included
BLOCK_PARAMS = {"__FRAME__": {"frameScale","frameX","frameY","frameRot","frameMirror"},
 "__CHROMA__": {"finChroma"}, "__MASK__": {"frameEdgeFade","frameCorner","frameSoft"},
 "__SHADOW_BG__": {"shadowAmt","shadowX","shadowY","shadowColor","bgColor","bgOpacity"}}
BASE_IDS = {p["id"] for p in EXTRA} - set().union(*BLOCK_PARAMS.values())

def defaults(params):
    out = {}
    for p in params:
        if p["type"] in ("curve","gradient","layerImage","layer"): continue
        out[p["id"]] = p.get("default", 0)
    return out

def find_button(controls, label):
    for i, c in enumerate(controls):
        if c.get("type") == "button" and c.get("label") == label:
            return controls.pop(i)
        if c.get("children"):
            b = find_button(c["children"], label)
            if b: return b
    return None

FIN_PRESETS = [("Soft Glow", {"finBloom":60,"finSat":15}),
               ("High Contrast", {"finContrast":45,"finSat":25,"finBlack":0.03}),
               ("Warm Film", {"finTemp":0.5,"finFade":25,"finGrain":30,"finVig":35}),
               ("Mono", {"finSat":-100,"finContrast":20}),
               ("Clean Bright", {"finBright":0.06,"finSat":10,"finGamma":1.1})]


TE_JS = r"""
// ---- claude_scripts2: stagger/animate exploded pieces ----
function tePieces() {
    var c = wfComp(), sel = (c.selectedLayers || []).slice();
    if (sel.length < 2) throw new Error("Select the exploded piece layers first (2 or more).");
    var order = Number(ui.get("teOrder"));
    sel.sort(function (a, b) { return (a.index || 0) - (b.index || 0); });
    if (order === 1) sel.reverse();
    if (order === 2) sel.sort(function (a, b) { return wfGet(a.position)[0] - wfGet(b.position)[0]; });
    if (order === 3) sel.sort(function (a, b) { return wfGet(a.position)[1] - wfGet(b.position)[1]; });
    return sel;
}
function teStagger() {
    var c = wfComp(), ls = tePieces(), step = Math.max(0, Number(ui.get("teStaggerF")) || 0) / (c.frameRate || 30);
    ls.forEach(function (l, i) { try { l.startTime = (Number(l.startTime) || 0) + i * step; } catch (err) { } });
    var msg = ls.length + " piece(s) staggered"; ui.setText("teStatus", msg); wfMsg(msg);
}
function teAnimate() {
    var c = wfComp(), ls = tePieces(), fps = c.frameRate || 30;
    var step = Math.max(0, Number(ui.get("teStaggerF")) || 0) / fps;
    var dur = Math.max(1, Number(ui.get("teDurF")) || 12) / fps, style = Number(ui.get("teStyle")), t0 = c.time;
    ls.forEach(function (l, i) {
        var t = t0 + i * step;
        try {
            var op = l.opacity; op.setValueAtTime(t, 0); op.setValueAtTime(t + dur, 100);
            if (style === 1 || style === 2) {
                var pos = l.position, v = pos.valueAtTime(t + dur), from = v.slice();
                if (style === 1) from[1] = Number(from[1]) + 60; else from[0] = Number(from[0]) - 60;
                pos.setValueAtTime(t, from); pos.setValueAtTime(t + dur, v);
            }
            if (style === 3) { var sc = l.scale, sv = sc.valueAtTime(t + dur); sc.setValueAtTime(t, sv.map(function () { return 0; })); sc.setValueAtTime(t + dur, sv); }
        } catch (err) { }
    });
    var msg = ls.length + " piece(s) animated in"; ui.setText("teStatus", msg); wfMsg(msg);
}
"""
TE_CONTROLS = {"id":"teSec2","type":"section","title":"After Explode","collapsed":False,"children":[
 {"id":"teOrder","type":"choice","label":"Piece Order","options":["Layer Order","Reverse","Left To Right","Top To Bottom"],"default":0},
 {"id":"teR3","type":"row","children":[
   {"id":"teStaggerF","type":"ruler","label":"Stagger","default":2,"unit":"f","step":1},
   {"id":"teDurF","type":"ruler","label":"Duration","default":12,"unit":"f","step":1}]},
 {"id":"teStyle","type":"choice","label":"Animate Style","options":["Fade","Rise Up","Slide In","Pop Scale"],"default":1},
 {"id":"teR4","type":"row","children":[
   {"id":"teStagB","type":"button","label":"Stagger Selected","onClick":"teStagger","style":"secondary"},
   {"id":"teAnimB","type":"button","label":"Animate Selected","onClick":"teAnimate","style":"secondary"}]}]}

def main():
    total = 0
    for bundle in BUNDLES:
        for d in sorted((ROOT/"claude-src"/bundle).iterdir()):
            if not d.is_dir(): continue
            slug = d.name
            name, cat, main_btn, summary = META[slug]
            m = json.loads((d/"plugin.json").read_text(encoding="utf-8"))
            m["name"] = {"en": name, "pt-BR": name}
            m["category"] = cat
            m["version"] = "1.1.0"
            en = f"{summary} Independent AUREA counterpart of \"{name}\", written from scratch. Not affiliated with or endorsed by its author."
            pt = f"{summary} Equivalente independente de \"{name}\" para o AUREA, escrito do zero. Sem vinculo com o autor original."
            assert len(en) <= 512 and len(pt) <= 512, (slug, len(en), len(pt))
            m["description"] = {"en": en, "pt-BR": pt}
            if m.get("kind") == "panel":
                panels = m.get("ui", {}).get("panels", [])
                if panels and main_btn:
                    ctrls = panels[0]["controls"]
                    btn = find_button(ctrls, main_btn)
                    if btn: ctrls.insert(0, btn)
                if slug == "textexploder":
                    ctrls = panels[0]["controls"]
                    if not any(c.get("id") == "teSec2" for c in ctrls):
                        ctrls.append(json.loads(json.dumps(TE_CONTROLS)))
                    js = (d/"main.js").read_text(encoding="utf-8")
                    if "teStagger" not in js:
                        (d/"main.js").write_text(js.rstrip()+"\n"+TE_JS, encoding="utf-8")
                (d/"plugin.json").write_text(json.dumps(m, indent=1, ensure_ascii=False)+"\n", encoding="utf-8")
                total += 1
                print(slug, "panel", cat)
                continue
            # shader / shader3d
            params = m.get("params", [])
            have = {p["id"] for p in params}
            wrapped = "finMix" in have
            target = min(58, max(52, len(params))) if len(params) < 50 else len(params)
            added = []
            for p in EXTRA:
                if len(params) + len(added) >= target: break
                if p["id"] not in have: added.append(p)
            # wrapper needs every BASE param it references; ensure included
            if len(params) < 50 or wrapped:
                for p in EXTRA:
                    if p["id"] in BASE_IDS and p["id"] not in have and p not in added:
                        added.append(p)
                # complete any partially-added block so no param is unused
                have_added = have | {p["id"] for p in added}
                for ids in BLOCK_PARAMS.values():
                    if ids & have_added:
                        for p in EXTRA:
                            if p["id"] in ids and p["id"] not in have_added:
                                added.append(p); have_added.add(p["id"])
            added_ids = {p["id"] for p in added} | have
            params = params + [p for p in added if p["id"] not in have]
            assert 50 <= len(params) <= 65, (slug, len(params))
            m["params"] = params
            # wrap final pass
            final = d / m["passes"][-1]["shader"]
            src = final.read_text(encoding="utf-8")
            if added or "claude_scripts2 finishing wrapper" in src:
                if "claude_scripts2 finishing wrapper" in src:
                    src = src[:src.index("// ---- claude_scripts2 finishing wrapper")].rstrip()+"\n"
                else:
                    assert src.count("vec4 aurea_main") == 1, slug
                    src = src.replace("vec4 aurea_main", "vec4 core_main")
                wrap = WRAPPER
                for marker, ids in BLOCK_PARAMS.items():
                    wrap = wrap.replace(marker, {"__FRAME__":FRAME,"__CHROMA__":CHROMA,
                        "__MASK__":MASK,"__SHADOW_BG__":SHADOW_BG}[marker] if ids <= added_ids else "")
                final.write_text(src.rstrip()+"\n"+wrap, encoding="utf-8")
            # presets: Default first (all defaults), keep existing, pad to 14
            defs = defaults(params)
            existing = [p for p in m.get("presets", []) if p.get("name") != "Default"]
            for p in existing:
                if not p.get("set"): p["set"] = dict(defs)
                p["set"] = {k: v for k, v in p["set"].items() if k in defs}
                if not p["set"]: p["set"] = dict(defs)
            presets = [{"id": "default", "name": "Default", "set": dict(defs)}]
            presets += existing[:13]
            i = 0
            while len(presets) < 14:
                nm, fin = FIN_PRESETS[i % len(FIN_PRESETS)]
                base = dict(existing[i % len(existing)]["set"]) if existing else dict(defs)
                base.update({k: v for k, v in fin.items() if k in defs})
                if not base: base = dict(defs)
                presets.append({"id": re.sub(r"[^a-z0-9]+","-",nm.lower()).strip("-")+f"-{i}",
                                "name": nm, "set": base})
                i += 1
            m["presets"] = presets[:14]
            if not m.get("margin"): m["margin"] = 256
            (d/"plugin.json").write_text(json.dumps(m, indent=1, ensure_ascii=False)+"\n", encoding="utf-8")
            total += 1
            print(slug, m["kind"], len(params), "params", len(m["presets"]), "presets")
    print("total", total)

if __name__ == "__main__":
    main()
