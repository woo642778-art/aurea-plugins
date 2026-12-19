// GLSL compile check against an AUREA header stub (glslang via WASM).
// Usage: npm install @webgpu/glslang && node tools/glsl_check.mjs plugins/*
import fs from 'node:fs'; import path from 'node:path';
import glslangModule from '@webgpu/glslang/dist/web-devel-onefile/glslang.js';
const glslang = await glslangModule();
function stub(m, pass, idx){
  let s = `#version 450
#define AUREA_PLUGIN 1
#define AUREA_PASS_INDEX ${idx}
#define AUREA_PASS_COUNT ${m.passes.length}
#define AUREA_COLOR_SRGB ${m.colorSpace==='srgb'?1:0}
layout(location=0) in vec2 v_uv;
layout(location=0) out vec4 o_color;
layout(binding=0) uniform sampler2D aurea_source;
`;
  let b=1;
  for (const name of Object.keys(pass.inputs||{})) s+=`layout(binding=${b++}) uniform sampler2D ${name};\n`;
  for (const [name,t] of Object.entries(m.textures||{})) s+=`layout(binding=${b++}) uniform sampler2D ${name};\n#define getFile(x) x\n`;
  s += `struct Aurea { vec4 resolution; vec4 time; vec4 layer; vec4 region; vec4 params[256]; };
layout(binding=12) uniform AureaBlock { Aurea aurea; };
const float AUREA_PI = 3.14159265358979;
vec2 aurea_px_to_uv(vec2 p){return p/max(aurea.region.zw,vec2(1.0));}
vec2 aurea_uv_to_px(vec2 p){return p*aurea.region.zw;}
vec2 aurea_layer_uv(vec2 p){return p;}
vec2 aurea_uv_from_layer(vec2 p){return p;}
float aurea_srgb_to_linear(float c){return pow(max(c,0.0),2.2);}
vec3 aurea_srgb_to_linear(vec3 c){return pow(max(c,vec3(0.0)),vec3(2.2));}
float aurea_linear_to_srgb(float c){return pow(max(c,0.0),0.4545);}
vec3 aurea_linear_to_srgb(vec3 c){return pow(max(c,vec3(0.0)),vec3(0.4545));}
float aurea_luma(vec3 c){return dot(c,vec3(0.2126,0.7152,0.0722));}
vec4 aurea_unpremultiply(vec4 c){return vec4(c.rgb/max(c.a,1e-5),c.a);}
vec4 aurea_premultiply(vec4 c){return vec4(c.rgb*c.a,c.a);}
float aurea_hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
vec2 aurea_hash2(vec2 p){return vec2(aurea_hash(p),aurea_hash(p+17.17));}
float aurea_noise(vec2 p){return aurea_hash(floor(p));}
float aurea_fbm(vec2 p,int o){return aurea_noise(p);}
`;
  if ((m.uses||[]).includes('history')) s+=`layout(binding=${b++}) uniform sampler2D aurea_history;\n#define AUREA_HISTORY 1\n`;
  if ((m.uses||[]).includes('audio')) s+=`layout(binding=${b++}) uniform sampler2D aurea_audio_spectrum;\nfloat aurea_audio(float x){return 0.0;}\nconst float AUREA_AUDIO_PEAK=0.0;\n#define AUREA_AUDIO 1\n`;
  let slot=0;
  for (const p of m.params||[]){
    if (p.type==='curve'){ s+=`float ${p.id}(float t){return t;}\n`; slot+=16; }
    else if (p.type==='gradient'){ s+=`vec4 ${p.id}(float t){return vec4(t);}\n`; slot+=32; }
    else if (p.type==='layerImage'){ s+=`layout(binding=${b++}) uniform sampler2D ${p.id};\n#define ${p.id}_connected (aurea.params[${slot}].x > 0.5)\n`; slot+=1; }
    else if (p.type==='color'){ s+=`#define ${p.id} (aurea.params[${slot}])\n`; slot+=1; }
    else if (p.type==='point'){ s+=`#define ${p.id} (aurea.params[${slot}].xy)\n`; slot+=1; }
    else { s+=`#define ${p.id} (aurea.params[${slot}].x)\n`; slot+=1; }
  }
  return s;
}
let fail=0, total=0;
for (const dir of process.argv.slice(2)){
  const m=JSON.parse(fs.readFileSync(path.join(dir,'plugin.json'),'utf8'));
  (m.passes||[]).forEach((pass,idx)=>{
    total++;
    const body=fs.readFileSync(path.join(dir,pass.shader),'utf8');
    const src=stub(m,pass,idx)+body+`\nvoid main(){ o_color = aurea_main(v_uv); }\n`;
    try{ glslang.compileGLSL(src,'fragment'); }
    catch(e){ fail++; console.log(`FAIL ${path.basename(dir)} ${pass.shader}\n${String(e).slice(0,1500)}\n`); }
  });
}
console.log(`compiled ${total-fail}/${total} passes, ${fail} failures`);
process.exit(fail?1:0);
