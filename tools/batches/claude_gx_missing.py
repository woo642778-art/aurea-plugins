#!/usr/bin/env python3
"""Generator: Red Giant effects Claude omitted (gx_missing).

Independent from-scratch AUREA counterparts. Research: docs/research/
claude_gx_missing.md. Run from repo root:
    python3 tools/batches/claude_gx_missing.py
Writes claude-src/gx_missing/<slug>/{plugin.json,passN.frag}.
Effect definitions live in gxm_part_a/b/c.py (imported at the end).
"""
import copy, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.dirname(__file__))
SHARED = open(os.path.join(ROOT, "tools", "shared.glsl")).read().rstrip() + "\n\n"
BLEND = ["Normal","Add","Multiply","Screen","Overlay","Soft Light","Hard Light",
         "Darken","Lighten","Difference","Exclusion","Subtract"]
def F(i,l,d,lo,hi): return {"id":i,"type":"float","label":l,"default":d,"min":lo,"max":hi}
def I(i,l,d,lo,hi): return {"id":i,"type":"int","label":l,"default":d,"min":lo,"max":hi}
def B(i,l,d=False): return {"id":i,"type":"bool","label":l,"default":d}
def E(i,l,o,d=0): return {"id":i,"type":"enum","label":l,"options":o,"default":d}
def C(i,l,d): return {"id":i,"type":"color","label":l,"default":d}
def Pt(i,l,d): return {"id":i,"type":"point","label":l,"default":d}
def A(i,l,d=0): return {"id":i,"type":"angle","label":l,"default":d,"min":-360,"max":360}
def L(i,l): return {"id":i,"type":"layerImage","label":l}
def preset(name,**kw):
    return {"id":name.lower().replace(" ","-").replace("'","").replace(".",""),
            "name":name,"set":kw}

COMMON = [
 F("glowAmount","Glow Amount (%)",0,0,300), F("glowRadius","Glow Radius (px)",30,0,240),
 F("glowThreshold","Glow Threshold (%)",55,0,100),
 F("glowSoftness","Glow Threshold Softness (%)",30,0,100),
 C("glowTint","Glow Tint","#FFD9A0"), F("glowSaturation","Glow Saturation (%)",100,0,300),
 E("glowBlendMode","Glow Blend Mode",["Add","Screen","Soft Light","Lighten"],0),
 I("glowQuality","Glow Quality",24,4,48),
 F("gradeBrightness","Grade Brightness (%)",100,0,300),
 F("gradeContrast","Grade Contrast (%)",100,0,300),
 F("gradeSaturation","Grade Saturation (%)",100,0,300),
 A("gradeHueShift","Grade Hue Shift",0), F("gradeGamma","Grade Gamma",1.0,0.2,3),
 F("gradeTemperature","Grade Temperature",0,-100,100),
 F("gradeTint","Grade Tint (G-M)",0,-100,100),
 F("gradeShadows","Grade Shadows",0,-100,100),
 F("gradeHighlights","Grade Highlights",0,-100,100),
 F("gradeVibrance","Grade Vibrance",0,-100,100),
 F("grainAmount","Grain Amount (%)",0,0,100), F("grainSize","Grain Size (px)",1.6,0.5,12),
 F("grainColorAmount","Grain Colour (%)",25,0,100), B("grainAnimated","Animated Grain",True),
 F("grainSoftness","Grain Softness (%)",35,0,100),
 F("vignetteAmount","Vignette Amount (%)",0,0,100),
 F("vignetteSize","Vignette Size (%)",62,0,100),
 F("vignetteSoftness","Vignette Softness (%)",58,0,100),
 C("vignetteColor","Vignette Colour","#000000"),
 E("finalBlendMode","Final Blend Mode",BLEND,0),
 F("amount","Amount (%)",100,0,100), F("blendOriginal","Blend With Original (%)",0,0,100),
 F("finalOpacity","Final Opacity (%)",100,0,100),
 I("seed","Seed",7,0,999),
]

HELPERS = r"""
float gx_cell_hash(vec2 q_c, float q_s){ return fx_hash(q_c + q_s*13.73); }
// 3x5 pseudo-glyph: deterministic bitmap per character code (own maths).
float gx_glyph(float q_code, vec2 q_uv){
    vec2 q_g = vec2(q_uv.x*3.0, q_uv.y*5.0);
    vec2 q_cell = floor(q_g); vec2 q_f = fract(q_g);
    if(q_cell.x<0.0||q_cell.x>2.0||q_cell.y<0.0||q_cell.y>4.0) return 0.0;
    float q_bit = fx_hash(vec2(q_code*7.31+q_cell.x*3.17, q_cell.y*5.71+q_code));
    float q_on = step(0.42, q_bit);
    vec2 q_d = abs(q_f-0.5);
    return q_on * smoothstep(0.5,0.32,max(q_d.x,q_d.y));
}
float gx_box(vec2 q_p, vec2 q_b){
    vec2 q_d = abs(q_p)-q_b;
    return length(max(q_d,0.0)) + min(max(q_d.x,q_d.y),0.0);
}
float gx_line(vec2 q_p, vec2 q_a, vec2 q_b){
    vec2 q_pa=q_p-q_a, q_ba=q_b-q_a;
    float q_h=clamp(dot(q_pa,q_ba)/max(dot(q_ba,q_ba),1e-6),0.0,1.0);
    return length(q_pa-q_ba*q_h);
}
float gx_aa(float q_d, float q_w){ return smoothstep(q_w,-q_w,q_d); }
vec3 gx_sat(vec3 q_c,float q_s){ return mix(vec3(fx_luma(q_c)),q_c,q_s); }
"""

GLOW = r"""
vec4 aurea_main(vec2 uv){
    if(glowAmount<0.01) return vec4(0.0);
    vec4 q_b = fx_blur_tex(fxa, uv, glowRadius, int(glowQuality+0.5));
    vec4 q_br = fx_bright(q_b, glowThreshold*0.01, 0.02+glowSoftness*0.006);
    vec3 q_g = mix(vec3(fx_luma(q_br.rgb)), q_br.rgb, glowSaturation*0.01);
    q_g *= fx_lin(glowTint.rgb)*2.2*(glowAmount*0.01);
    return vec4(max(q_g,vec3(0.0)), clamp(fx_luma(q_g),0.0,1.0));
}
"""
FINISH = r"""
vec3 gx_grade(vec3 q_rgb){
    q_rgb = pow(max(q_rgb,vec3(0.0)), vec3(1.0/max(gradeGamma,0.05)));
    q_rgb = (q_rgb-0.18)*gradeContrast*0.01+0.18;
    q_rgb *= gradeBrightness*0.01;
    q_rgb *= vec3(1.0+gradeTemperature*0.0028, 1.0-gradeTint*0.0022,
                  1.0-gradeTemperature*0.0028);
    float q_l = fx_luma(q_rgb); float q_sh = 1.0-clamp(q_l,0.0,1.0);
    q_rgb += gradeShadows*0.0016*q_sh*q_sh;
    q_rgb += gradeHighlights*0.0016*clamp(q_l,0.0,1.0)*clamp(q_l,0.0,1.0);
    vec3 q_hsv = fx_rgb2hsv(max(q_rgb,vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + gradeHueShift/6.2831853);
    q_hsv.y = clamp(q_hsv.y*gradeSaturation*0.01
        + gradeVibrance*0.01*(1.0-q_hsv.y)*q_hsv.y, 0.0, 1.0);
    return fx_hsv2rgb(q_hsv);
}
vec4 aurea_main(vec2 uv){
    vec4 q_base = textureLod(fxa, uv, 0.0);
    vec4 q_glow = textureLod(fxb, uv, 0.0);
    vec4 q_st = fx_straight(q_base);
    int q_gm = int(floor(glowBlendMode+0.5));
    vec3 q_rgb = q_st.rgb;
    if(q_gm==1) q_rgb = q_rgb+q_glow.rgb-q_rgb*q_glow.rgb;
    else if(q_gm==2) q_rgb = fx_blend(q_rgb, clamp(q_rgb+q_glow.rgb,0.0,1.5), 5.0);
    else if(q_gm==3) q_rgb = max(q_rgb, q_glow.rgb);
    else q_rgb = q_rgb+q_glow.rgb;
    float q_a = clamp(q_base.a+q_glow.a*(1.0-q_base.a),0.0,1.0);
    q_rgb = gx_grade(max(q_rgb,vec3(0.0)));
    vec4 q_eff = fx_out(vec4(q_rgb,q_a));
    vec4 q_src = fx_src(uv);
    vec4 q_comp = fx_composite(q_eff, q_src, finalBlendMode);
    float q_mix = clamp(amount*0.01*(1.0-blendOriginal*0.01),0.0,1.0);
    vec4 q_res = mix(q_src, q_comp, q_mix);
    if(grainAmount>0.01){
        vec2 q_gp = floor(fx_px(uv)/max(grainSize,0.25));
        float q_fr = grainAnimated>0.5 ? floor(aurea.time.y) : 0.0;
        vec3 q_h = vec3(fx_hash(q_gp+float(seed)*1.31+q_fr*17.17),
                        fx_hash(q_gp+43.7+float(seed)+q_fr*29.31),
                        fx_hash(q_gp+91.3+float(seed)*0.71+q_fr*41.77));
        vec3 q_s = vec3(fx_noise(q_gp*0.85+q_fr*3.1),
                        fx_noise(q_gp*0.85+27.9+q_fr*3.1),
                        fx_noise(q_gp*0.85+63.4+q_fr*3.1));
        vec3 q_gr = mix(q_h,q_s,grainSoftness*0.01)-0.5;
        q_gr = mix(vec3(q_gr.x), q_gr, grainColorAmount*0.01);
        vec4 q_rst = fx_straight(q_res);
        q_rst.rgb = max(q_rst.rgb+q_gr*grainAmount*0.0035, vec3(0.0));
        q_res = fx_out(q_rst);
    }
    if(vignetteAmount>0.01){
        vec2 q_luv = aurea_layer_uv(uv);
        float q_d = length((q_luv-0.5)*vec2(1.0,1.15))*1.7;
        float q_v = smoothstep(vignetteSize*0.011,
            vignetteSize*0.011+0.15+vignetteSoftness*0.008,q_d)*vignetteAmount*0.01;
        vec4 q_rst = fx_straight(q_res);
        q_rst.rgb = mix(q_rst.rgb, fx_lin(vignetteColor.rgb), clamp(q_v,0.0,1.0));
        q_res = fx_out(q_rst);
    }
    return q_res*clamp(finalOpacity*0.01,0.0,1.0);
}
"""

PLUGINS=[]
def add(slug,name,category,summary,params,presets,shader,margin=128,finish=None,uses=None):
    common=copy.deepcopy(COMMON)
    for q in common:
        if finish and q["id"] in finish: q["default"]=finish[q["id"]]
    params=params+common
    assert 50<=len(params)<=65,(slug,len(params))
    assert len({q["id"] for q in params})==len(params),(slug,"dup id")
    assert len(presets)==13,(slug,len(presets))
    assert len(category)<=32,(slug,category)
    by={q["id"]:q for q in params}
    for pr in presets:
        assert pr["set"],(slug,pr["name"],"empty set")
        for k,v in pr["set"].items():
            assert k in by,(slug,pr["name"],k)
            q=by[k]
            if q["type"] in ("float","int","angle","enum"):
                assert q.get("min",-1e9)<=v<=q.get("max",len(q.get("options",[1]))-1),(slug,pr["name"],k,v)
    en=(f"{summary} Independent counterpart of the Red Giant tool \"{name}\" "
        f"for AUREA, written from scratch. Not affiliated with or endorsed by Maxon or Red Giant.")
    pt=(f"{summary} Equivalente independente da ferramenta \"{name}\" da Red Giant "
        f"para o AUREA, escrito do zero. Sem vinculo com a Maxon ou a Red Giant.")
    assert len(en)<=512 and len(pt)<=512,(slug,len(en),len(pt))
    manifest={"aureaPlugin":3.1,"id":f"community.red-giant.{slug}","version":"1.0.0",
      "author":"aurea-plugins (independent implementation)",
      "name":{"en":name,"pt-BR":name},"description":{"en":en,"pt-BR":pt},
      "category":category,"kind":"shader","params":params,
      "presets":[preset("Default")]+presets,
      "passes":[{"shader":"pass1.frag","target":"fxa"},
                {"shader":"pass2.frag","target":"fxb","scale":0.25,"inputs":{"fxa":"fxa"}},
                {"shader":"pass3.frag","inputs":{"fxa":"fxa","fxb":"fxb"}}],
      "margin":margin}
    if uses: manifest["uses"]=uses
    PLUGINS.append({"slug":slug,"manifest":manifest,
                    "shaders":[HELPERS+shader,GLOW,FINISH]})

def main():
    import gxm_part_a, gxm_part_b, gxm_part_c  # noqa: F401  (register effects)
    seen=set()
    for entry in PLUGINS:
        assert entry["slug"] not in seen, entry["slug"]; seen.add(entry["slug"])
        m=entry["manifest"]
        defaults={q["id"]:q["default"] for q in m["params"]
                  if q["type"] not in ("curve","gradient","layerImage") and "default" in q}
        m["presets"][0]["set"]=defaults
        out=os.path.join(ROOT,"claude-src","gx_missing",entry["slug"])
        os.makedirs(out,exist_ok=True)
        with open(os.path.join(out,"plugin.json"),"w") as fh:
            json.dump(m,fh,indent=2,ensure_ascii=False); fh.write("\n")
        for idx,sh in enumerate(entry["shaders"],1):
            with open(os.path.join(out,f"pass{idx}.frag"),"w") as fh:
                fh.write(SHARED+sh.strip()+"\n")
        print(f"{entry['slug']}: {len(m['params'])} params, {len(m['presets'])} presets")
    print(f"total {len(PLUGINS)}")

if __name__=="__main__":
    main()
