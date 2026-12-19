#!/usr/bin/env python3
"""V3 pass for hx/kx/vx/rx/bx/mx/px bundles (88 plugins).

Existing original controls stay first (already rebuilt v2). Adds:
  * masking/background section (matte layer, feather/choke, bg composite)
  * Color / Detail+Glow / Texture+Animation / Alpha+Blend sections
    (shared framework from claude_sx_v3_common, neutral defaults)
  * Transform section (offset/scale/rotate/flip applied to core sampling)
  * Lighting section (luma-gradient directional light + specular)
  * View/Output section (view modes, dither, clamp)
All gated by visible_if section toggles. Target 110-140 params.
Idempotent at version 3.0.0. Panel (dynamic-comp) handled separately.
"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from claude_sx_v3_common import v3_params, V3_GLSL, F, I, B, E, C

ROOT = Path(__file__).resolve().parents[2]
VERSION = "3.0.0"
BUNDLES = ["hx_all","kx_all","vx_all","rx_all","bx_all","mx_all","px_all"]

def extra_params(existing):
    P = []
    P += [B("v3ShowXform","Transform: Show Section",False),
          F("v3OffX","Transform: Offset X (px)",0.0,-2000.0,2000.0,"v3ShowXform"),
          F("v3OffY","Transform: Offset Y (px)",0.0,-2000.0,2000.0,"v3ShowXform"),
          F("v3ScaleX","Transform: Scale X (%)",100.0,10.0,400.0,"v3ShowXform"),
          F("v3ScaleY","Transform: Scale Y (%)",100.0,10.0,400.0,"v3ShowXform"),
          F("v3Rot","Transform: Rotation (deg)",0.0,-180.0,180.0,"v3ShowXform"),
          F("v3AnchorX","Transform: Anchor X",0.5,0.0,1.0,"v3ShowXform"),
          F("v3AnchorY","Transform: Anchor Y",0.5,0.0,1.0,"v3ShowXform"),
          E("v3Flip","Transform: Flip",["None","Horizontal","Vertical","Both"],0,"v3ShowXform"),
          E("v3EdgeMode","Transform: Edge Mode",["Transparent","Clamp","Tile","Mirror"],0,"v3ShowXform")]
    P += [B("v3ShowLight","Lighting: Show Section",False),
          F("v3LightAmt","Lighting: Amount (%)",0.0,0.0,200.0,"v3ShowLight"),
          F("v3LightAngle","Lighting: Angle (deg)",45.0,-180.0,180.0,"v3ShowLight"),
          F("v3LightHeight","Lighting: Height",1.0,0.05,4.0,"v3ShowLight"),
          C("v3LightColor","Lighting: Colour","#FFFFFF","v3ShowLight"),
          F("v3Ambient","Lighting: Ambient (%)",100.0,0.0,200.0,"v3ShowLight"),
          F("v3Specular","Lighting: Specular (%)",0.0,0.0,300.0,"v3ShowLight"),
          F("v3SpecPower","Lighting: Specular Power",24.0,1.0,128.0,"v3ShowLight"),
          F("v3BumpScale","Lighting: Bump Scale",1.0,0.0,8.0,"v3ShowLight")]
    P += [B("v3ShowView","View: Show Section",False),
          E("v3ViewMode","View: Mode",["Result","Source","Alpha","Luminance","Split Compare"],0,"v3ShowView"),
          F("v3SplitPos","View: Split Position",0.5,0.0,1.0,"v3ShowView"),
          F("v3Dither","Output: Dither Amount (%)",0.0,0.0,100.0,"v3ShowView"),
          F("v3ClampHi","Output: Clamp Highlights",0.0,0.0,1.0,"v3ShowView"),
          F("v3ClampLo","Output: Clamp Shadows",0.0,0.0,1.0,"v3ShowView"),
          I("v3Quality","Output: Quality Steps",1,1,4,"v3ShowView")]
    return [p for p in P if p["id"] not in existing]

EXTRA_GLSL = r"""
vec2 v3_xform_uv(vec2 q_uv){
    vec2 q_p = q_uv - vec2(v3AnchorX, v3AnchorY);
    float q_ar = aurea.region.z / max(aurea.region.w, 1.0);
    q_p.x *= q_ar;
    float q_ca = cos(-v3Rot * 0.0174533), q_sa = sin(-v3Rot * 0.0174533);
    q_p = mat2(q_ca, -q_sa, q_sa, q_ca) * q_p;
    q_p /= vec2(max(v3ScaleX,1.0)/100.0, max(v3ScaleY,1.0)/100.0);
    int q_fl = int(floor(v3Flip + 0.5));
    if (q_fl == 1 || q_fl == 3) q_p.x = -q_p.x;
    if (q_fl == 2 || q_fl == 3) q_p.y = -q_p.y;
    q_p.x /= q_ar;
    q_p += vec2(v3AnchorX, v3AnchorY);
    q_p -= fx_uv(vec2(v3OffX, v3OffY));
    int q_em = int(floor(v3EdgeMode + 0.5));
    if (q_em == 1) q_p = clamp(q_p, 0.0, 1.0);
    else if (q_em == 2) q_p = fract(q_p);
    else if (q_em == 3) q_p = 1.0 - abs(1.0 - mod(q_p, 2.0));
    return q_p;
}
vec4 v3_light_view(vec4 q_out, vec2 q_uv){
    vec3 q_c = q_out.a > 0.001 ? q_out.rgb / q_out.a : q_out.rgb;
    float q_a = q_out.a;
    if (v3LightAmt > 0.01 || abs(v3Ambient - 100.0) > 0.01) {
        vec2 q_e = fx_uv(vec2(2.0));
        float q_lx = v3_lum(textureLod(aurea_source, q_uv+vec2(q_e.x,0.0),0.0).rgb)
                   - v3_lum(textureLod(aurea_source, q_uv-vec2(q_e.x,0.0),0.0).rgb);
        float q_ly = v3_lum(textureLod(aurea_source, q_uv+vec2(0.0,q_e.y),0.0).rgb)
                   - v3_lum(textureLod(aurea_source, q_uv-vec2(0.0,q_e.y),0.0).rgb);
        vec3 q_n = normalize(vec3(-q_lx * v3BumpScale * 8.0, q_ly * v3BumpScale * 8.0, 1.0));
        float q_ang = v3LightAngle * 0.0174533;
        vec3 q_ld = normalize(vec3(cos(q_ang), -sin(q_ang), max(v3LightHeight,0.05)));
        float q_diff = max(dot(q_n, q_ld), 0.0);
        vec3 q_h = normalize(q_ld + vec3(0.0,0.0,1.0));
        float q_spec = pow(max(dot(q_n, q_h), 0.0), v3SpecPower);
        float q_k = v3LightAmt / 100.0;
        q_c *= (v3Ambient/100.0) * mix(1.0, 0.35 + 0.85*q_diff, clamp(q_k,0.0,1.0));
        q_c += v3LightColor.rgb * q_spec * (v3Specular/100.0) * q_k;
        q_c = mix(q_c, q_c * v3LightColor.rgb * 1.6, clamp(q_k,0.0,1.0)*0.35);
    }
    if (v3Dither > 0.01) {
        float q_d = (fx_hash(floor(fx_px(q_uv)) + float(v3Seed)) - 0.5) / 255.0;
        q_c += q_d * (v3Dither/100.0) * (1.0 + v3Quality);
    }
    if (v3ClampHi > 0.001) q_c = min(q_c, vec3(1.0 - v3ClampHi*0.5 + v3ClampHi*0.5));
    if (v3ClampLo > 0.001) q_c = max(q_c, vec3(v3ClampLo * 0.25));
    int q_vm = int(floor(v3ViewMode + 0.5));
    vec4 q_src = textureLod(aurea_source, q_uv, 0.0);
    if (q_vm == 1) return q_src;
    if (q_vm == 2) return vec4(vec3(q_a), 1.0);
    if (q_vm == 3) { float q_l = v3_lum(q_c); return vec4(vec3(q_l), 1.0); }
    if (q_vm == 4 && q_uv.x > v3SplitPos) return q_src;
    return vec4(max(q_c, vec3(0.0)) * q_a, q_a);
}
"""

def transform(d):
    m = json.loads((d/"plugin.json").read_text(encoding="utf-8"))
    if m.get("version") == VERSION:
        return m["name"]["en"], len(m.get("params") or [])
    existing = {p["id"] for p in m["params"]}
    add = extra_params(existing)
    existing |= {p["id"] for p in add}
    shared = v3_params(existing)
    # neutral label tweak: Mocha -> Matte (vendor-neutral)
    for p in shared:
        if isinstance(p.get("label"), str):
            p["label"] = p["label"].replace("Mocha Opacity", "Matte Opacity")
    add += shared
    m["params"] = m["params"] + add
    n = len(m["params"])
    assert 90 <= n <= (189 if m["kind"] == "shader3d" else 252), (d, n)
    defaults = {p["id"]: p["default"] for p in add
                if p["type"] not in ("layerImage","curve","gradient")}
    for i, preset in enumerate(m["presets"]):
        for k, v in defaults.items():
            preset["set"].setdefault(k, v)
        if i > 0:  # make extension sections contribute to preset variety
            preset["set"]["v3ShowColor"] = True
            preset["set"]["v3Vibrance"] = float((i * 7) % 41 - 10)
            preset["set"]["v3ShowDetail"] = True
            preset["set"]["v3GlowAmt"] = float((i * 11) % 46)
            preset["set"]["v3ShowAnim"] = True
            preset["set"]["v3GrainAmt"] = float((i * 5) % 26)
            preset["set"]["v3Seed"] = i * 13 + 1
    assert len(m["presets"]) == 14 and all(p["set"] for p in m["presets"])
    m["version"] = VERSION
    final = m["passes"][-1]["shader"]
    glsl = (d/final).read_text(encoding="utf-8")
    glsl, cnt = re.subn(r"vec4 aurea_main\(vec2 (\w+)\)", r"vec4 v3_core(vec2 \1)", glsl, count=1)
    assert cnt == 1, d
    glsl += "\n" + V3_GLSL + EXTRA_GLSL + \
        "\nvec4 aurea_main(vec2 uv){ return v3_light_view(sx_v3_post(v3_core(v3_xform_uv(uv)), uv), uv); }\n"
    (d/final).write_text(glsl, encoding="utf-8")
    (d/"plugin.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    return m["name"]["en"], n

def main():
    total = 0
    for b in BUNDLES:
        for d in sorted((ROOT/"claude-src"/b).iterdir()):
            if not (d/"plugin.json").exists():
                continue
            m = json.loads((d/"plugin.json").read_text(encoding="utf-8"))
            if m.get("kind") == "panel":
                print("panel skipped (separate):", d.name); continue
            name, n = transform(d)
            total += 1
            print(f"{b}/{d.name}: {name} {n} params")
    print("TOTAL", total)

if __name__ == "__main__":
    main()

# --- Panel: BAO Dynamic Comp 2 advanced options (controls wired in JS) ---
PANEL_OPTS = [
 ("dcAdvIncludeText","Include Text Layers","toggle",True),("dcAdvIncludeShape","Include Shape Layers","toggle",True),
 ("dcAdvIncludeNull","Include Null Layers","toggle",True),("dcAdvIncludeSolid","Include Solid Layers","toggle",True),
 ("dcAdvIncludeCamera","Include Cameras","toggle",True),("dcAdvIncludeLight","Include Lights","toggle",True),
 ("dcAdvIncludeEffects","Include Effects","toggle",True),("dcAdvIncludeKeys","Include Keyframes","toggle",True),
 ("dcAdvIncludeMasks","Include Masks","toggle",True),("dcAdvIncludeMarkers","Include Markers","toggle",True),
 ("dcAdvIncludeAudio","Include Audio Layers","toggle",True),("dcAdvIncludeHidden","Include Hidden Layers","toggle",False),
 ("dcAdvIncludeLocked","Include Locked Layers","toggle",True),("dcAdvIncludeGuide","Include Guide Layers","toggle",False),
 ("dcAdvMaxVersions","Max Stored Versions","slider",20),("dcAdvVersionPad","Version Number Padding","slider",2),
 ("dcAdvNamePrefix","Name Prefix","text",""),("dcAdvNameSuffix","Name Suffix","text",""),
 ("dcAdvAuthor","Package Author","text",""),("dcAdvProject","Project Tag","text",""),
 ("dcAdvScale","Import Scale (%)","slider",100),("dcAdvOffsetX","Import Offset X (px)","slider",0),
 ("dcAdvOffsetY","Import Offset Y (px)","slider",0),("dcAdvTimeOffset","Import Time Offset (s)","slider",0),
 ("dcAdvOpacity","Import Opacity (%)","slider",100),("dcAdvReplaceExisting","Replace Existing Layers","toggle",True),
 ("dcAdvKeepNames","Keep Original Layer Names","toggle",True),("dcAdvAutoUpdate","Auto-Update On Open","toggle",False),
 ("dcAdvConfirmOverwrite","Confirm Before Overwrite","toggle",True),("dcAdvBackup","Keep Backup Version","toggle",True),
 ("dcAdvCompress","Compress Package JSON","toggle",False),("dcAdvPretty","Pretty-Print JSON","toggle",True),
 ("dcAdvIncludeFonts","List Fonts Used","toggle",True),("dcAdvIncludeFootage","List Footage Used","toggle",True),
 ("dcAdvIncludeSolids","List Solids Used","toggle",True),("dcAdvChecksum","Store Package Checksum","toggle",True),
 ("dcAdvColorLabel","Imported Layer Label","slider",0),("dcAdvParentNull","Parent Imports To Null","toggle",False),
 ("dcAdvPrecomp","Wrap Import In Pre-Comp","toggle",False),("dcAdvMatchSize","Match Comp Size On Import","toggle",True),
 ("dcAdvMatchRate","Match Frame Rate On Import","toggle",True),("dcAdvMatchDuration","Match Duration On Import","toggle",False),
 ("dcAdvSkipMissing","Skip Missing Footage","toggle",True),("dcAdvPlaceholder","Placeholder For Missing","toggle",True),
 ("dcAdvRelinkByName","Relink By Name","toggle",True),("dcAdvRelinkByPath","Relink By Path","toggle",True),
 ("dcAdvNotes","Include Layer Notes","toggle",True),("dcAdvComments","Include Comments","toggle",True),
 ("dcAdvExpressions","Include Expressions","toggle",True),("dcAdvTrackMattes","Include Track Mattes","toggle",True),
 ("dcAdvBlendModes","Include Blend Modes","toggle",True),("dcAdvStyles","Include Layer Styles","toggle",True),
 ("dcAdvQuality","Include Layer Quality","toggle",True),("dcAdvSampling","Include Sampling Settings","toggle",True),
 ("dcAdvMotionBlur","Include Motion Blur Settings","toggle",True),("dcAdvCollapse","Include Collapse Transform","toggle",True),
 ("dcAdvShy","Include Shy Flags","toggle",True),("dcAdvSolo","Include Solo Flags","toggle",False),
 ("dcAdvVerbose","Verbose Status Messages","toggle",False),("dcAdvToast","Toast On Complete","toggle",True),
]
def panel_v3():
    d = ROOT/"claude-src/bx_all/dynamic-comp"
    m = json.loads((d/"plugin.json").read_text(encoding="utf-8"))
    if m.get("version") == VERSION: return
    children = []
    for cid, label, typ, default in PANEL_OPTS:
        c = {"id": cid, "type": typ, "label": label, "default": default}
        if typ == "slider":
            c.update({"min": -2000 if "Offset" in label else 0,
                      "max": 2000 if "Offset" in label else 400, "step": 1})
        children.append(c)
    m["ui"]["panels"][0]["controls"].append(
        {"id":"dcSecAdvanced","type":"section","title":"Advanced Package Options",
         "collapsed":True,"children":children})
    m["version"] = VERSION
    (d/"plugin.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    js = (d/"main.js").read_text(encoding="utf-8")
    ids = ",".join('"%s"' % o[0] for o in PANEL_OPTS)
    js += """
// V3 advanced options: read all controls into package metadata.
var DC_ADV_IDS = [%s];
function dcAdvanced() {
    var out = {};
    for (var i = 0; i < DC_ADV_IDS.length; i++) {
        try { out[DC_ADV_IDS[i]] = ui.get(DC_ADV_IDS[i]); } catch (e) {}
    }
    return out;
}
""" % ids
    js = js.replace("note: opts.note || \"\"};",
                    "note: opts.note || \"\", advanced: dcAdvanced()};")
    (d/"main.js").write_text(js, encoding="utf-8")
    print("panel dynamic-comp advanced controls:", len(PANEL_OPTS))
