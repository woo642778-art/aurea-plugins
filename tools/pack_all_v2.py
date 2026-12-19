#!/usr/bin/env python3
"""Pack plugins/ (mine) + claude-src/ (rebuilt Claude + missing) into
dist/<OriginalVendorName>.zip bundles."""
import json, subprocess, sys, zipfile, shutil
from collections import defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent; DIST=ROOT/"dist"
BUNDLE_MAP={
 "cx_all":"BorisFX_Continuum","cx_missing":"BorisFX_Continuum","cx_missing2":"BorisFX_Continuum",
 "sx_all":"BorisFX_Sapphire","sx_missing":"BorisFX_Sapphire","sx_missing2":"BorisFX_Sapphire",
 "suites_missing2":"IgnitePro",
 "gx_all":"RedGiant","gx_missing":"RedGiant",
 "cycore_cc_all":"Cycore_CC","hx_all":"BorisFX_Silhouette",
 "kx_all":"Crossphere","vx_all":"Video_Copilot","rx_all":"REVisionFX",
 "bx_all":"BAO","mx_all":"Mettle","px_all":"Plugin_Everything",
 "lx_all":"ProductionCrate_LaForge","Zaebects_Bundle":"Zaebects",
 "ElementSupply_Co":"ElementSupply_Co","Rowbyte_Plugins_Bundle":"Rowbyte",
 "Satori_Plugins_Bundle":"Satori","Pixel_Sorter_Studio_Bundle":"Pixel_Sorter_Studio",
 "Animation_Rigging_Tools_Bundle":"Animation_Rigging_Tools",
 "Workflow_Utilities_Bundle":"Workflow_Utilities",
 "Media_Production_Tools_Bundle":"Media_Production_Tools",
 "Cut_n_Pack_CuttanaNir_2_Flex_Keystone_Liquids_Motion_Path_Pro":"Motion_Tools_Extra",
 "ExpressCode_Karton_Textlab_Pro_Text_Animator_Suite_TextEvo_2":"Text_Tools",
 "Shake_Sauce_XOscillator_Pro_Camera3D_Toolkit_Pro_Bundle":"Shake_Camera_Tools",
}
CAT_MAP=[("DigiEffects","DigiEffects"),("Ignite Pro","IgnitePro"),("OLM","OLM_Plugins"),
 ("Omino","Omino"),("CROSSPHERE","Crossphere"),("Silhouette","BorisFX_Silhouette"),
 ("Rowbyte","Rowbyte"),("ProductionCrate","ProductionCrate_LaForge"),
 ("RE:Vision","REVisionFX"),("Video Copilot","Video_Copilot"),("Mettle","Mettle"),
 ("Plugin Everything","Plugin_Everything"),("Pixel Sorter Studio","Pixel_Sorter_Studio"),
 ("Zaebects","Zaebects"),("AE ","AE_Native_Effects"),("Universe","RedGiant"),
 ("Trapcode","RedGiant"),("Boris FX Silhouette","BorisFX_Silhouette"),
 ("aescripts","aescripts_Tools"),("AEScripts","aescripts_Tools")]
def txt(v): return v.get("en") if isinstance(v,dict) else v
def main():
 if DIST.exists(): shutil.rmtree(DIST)
 bundles=defaultdict(list)
 # mine via existing vendor logic
 sys.path.insert(0,str(ROOT/"tools"))
 import importlib.util
 spec=importlib.util.spec_from_file_location("pa",ROOT/"tools/pack_all.py"); pa=importlib.util.module_from_spec(spec); spec.loader.exec_module(pa)
 jobs=[]
 for d in sorted((ROOT/"plugins").iterdir()):
  if d.is_dir():
   m=json.loads((d/"plugin.json").read_text()); jobs.append((pa.vendor_of(m["id"],d.name),d))
 for bdir in sorted((ROOT/"claude-src").iterdir()):
  if not bdir.is_dir() or bdir.name.startswith("_"): continue
  for d in sorted(bdir.iterdir()):
   if not (d/"plugin.json").exists(): continue
   m=json.loads((d/"plugin.json").read_text())
   if bdir.name=="misc_missing":
    bundle="Cycore_CC" if txt(m.get("name","")).startswith("CC ") else "AutoKroma_Mocha"
   elif bdir.name in ("suites_missing","small_missing","extra_missing"):
    cat=txt(m.get("category")) or ""; bundle=next((v for k,v in CAT_MAP if cat.startswith(k)),"aescripts_Tools")
   else: bundle=BUNDLE_MAP.get(bdir.name,bdir.name)
   jobs.append((bundle,d))
 seen=set()
 for bundle,d in jobs:
  out_dir=DIST/bundle; out_dir.mkdir(parents=True,exist_ok=True)
  out=out_dir/f"{d.name}.aureaplugin"
  if out in seen: out=out_dir/f"{d.parent.name}-{d.name}.aureaplugin"
  seen.add(out)
  r=subprocess.run([sys.executable,str(ROOT/"tools/pack_plugin.py"),str(d),"-o",str(out)],capture_output=True,text=True)
  if r.returncode!=0:
   print("FAIL",d,r.stdout,r.stderr); return 1
  bundles[bundle].append(out)
 for bundle,files in sorted(bundles.items()):
  zp=DIST/f"{bundle}.zip"
  with zipfile.ZipFile(zp,"w",zipfile.ZIP_DEFLATED) as z:
   for f in files: z.write(f,f.name)
  print(f"{bundle}.zip: {len(files)} plugins, {zp.stat().st_size} bytes")
 print("TOTAL",sum(len(v) for v in bundles.values()))
 return 0
if __name__=="__main__": sys.exit(main())
