#!/usr/bin/env python3
"""Render generated plugins at 1920x1080 in headless Chromium (WebGL2) and save one PNG per effect.

    python3 tools/ccfx/preview.py --suite continuum [--only slug,slug] [--time 1.0]
                                  [--set radius=40,amount=2] [--out DIR] [--sheet sheet.jpg]

The passes are translated to GLSL ES 3.00 with an emulated AUREA header (linear premultiplied
float working space, margins, pass scales, package textures, points/colours/angles converted as
the engine does). The test image is a 1920x1080 layer with rounded transparent corners, HDR
highlights (sun x8, city lights x5), large/small/tiny text, a 1 px grid, colour bars and a gray
ramp, a shaded sphere and a half-transparent hole, so steps, banding, aliasing and alpha errors
show up at 1:1.

Outputs (in --out, default <suite>/_preview): <slug>.png at full size (margin capped at 128 px),
crops/<slug>.png (four 1:1 crops: sun, text, grid, ramp) and the optional contact sheet.
"""
import argparse
import base64
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
W, H = 1920, 1080
MARGIN_CAP = 128

PAGE = r"""<!DOCTYPE html><html><head><meta charset="utf-8"></head><body><script>
const W = __W__, H = __H__, MARGIN_CAP = __MCAP__;
function srgb2lin(c){ return c <= 0.04045 ? c/12.92 : Math.pow((c+0.055)/1.055, 2.4); }
function hexColor(v){
  if (Array.isArray(v)) return [srgb2lin(v[0]), srgb2lin(v[1]), srgb2lin(v[2]), v.length>3?v[3]:1];
  const h = v.replace('#',''); const n = i => parseInt(h.substr(i,2),16)/255;
  return [srgb2lin(n(0)), srgb2lin(n(2)), srgb2lin(n(4)), h.length>=8?n(6):1];
}
function rng(seed){ let s = seed>>>0; return () => { s = (Math.imul(s,1664525) + 1013904223)>>>0; return s/4294967296; }; }
function makeTestImage(){
  const cv = document.createElement('canvas'); cv.width=W; cv.height=H; const g = cv.getContext('2d');
  const hv = document.createElement('canvas'); hv.width=W; hv.height=H; const hg = hv.getContext('2d');
  const R = rng(7);
  g.save(); g.beginPath(); g.roundRect(6,6,W-12,H-12,70); g.clip();
  let gr = g.createLinearGradient(0,0,0,700); gr.addColorStop(0,'#0b1d48'); gr.addColorStop(0.55,'#3c5fa0'); gr.addColorStop(0.85,'#e59a5b'); gr.addColorStop(1,'#f6c27a');
  g.fillStyle=gr; g.fillRect(0,0,W,H);
  for (let i=0;i<40;i++){ const x=R()*W, y=80+R()*380, r=40+R()*120; const cg=g.createRadialGradient(x,y,0,x,y,r);
    cg.addColorStop(0,'rgba(255,235,220,0.18)'); cg.addColorStop(1,'rgba(255,235,220,0)'); g.fillStyle=cg; g.beginPath(); g.arc(x,y,r,0,7); g.fill(); }
  g.fillStyle='#fff6dc'; g.beginPath(); g.arc(1350,380,58,0,7); g.fill();
  hg.fillStyle='#fff'; hg.beginPath(); hg.arc(1350,380,52,0,7); hg.fill();
  g.fillStyle='#3d5a6c'; g.beginPath(); g.moveTo(0,640);
  for (let x=0;x<=W;x+=20) g.lineTo(x, 600 - 60*Math.sin(x*0.004) - 30*Math.sin(x*0.011+1.3)); g.lineTo(W,H); g.lineTo(0,H); g.fill();
  g.fillStyle='#2a4b2c'; g.beginPath(); g.moveTo(0,760);
  for (let x=0;x<=W;x+=10) g.lineTo(x, 700 - 50*Math.sin(x*0.006+0.5) - 18*Math.sin(x*0.03)); g.lineTo(W,H); g.lineTo(0,H); g.fill();
  for (let i=0;i<9000;i++){ const x=R()*W, y=690+R()*390; const r=1+R()*4; const v=40+R()*90;
    g.fillStyle=`rgb(${(v*0.45)|0},${v|0},${(v*0.35)|0})`; g.beginPath(); g.arc(x,y,r,0,7); g.fill(); }
  const R2 = rng(11);
  for (let i=0;i<18;i++){ const bx=40+i*34, bw=28+R2()*10, bh=120+R2()*220; g.fillStyle='#14161f'; g.fillRect(bx, 760-bh, bw, bh+10);
    for (let k=0;k<10;k++){ if (R2()<0.45) continue; const wx=bx+4+((k%2)*12), wy=760-bh+12+Math.floor(k/2)*22; if (wy>750) continue;
      g.fillStyle='#ffd27a'; g.fillRect(wx,wy,5,7); hg.fillStyle='rgba(255,255,255,0.6)'; hg.fillRect(wx,wy,5,7); } }
  gr = g.createRadialGradient(860,760,10,900,800,130); gr.addColorStop(0,'#ffffff'); gr.addColorStop(0.25,'#ff5a5a'); gr.addColorStop(1,'#3a0610');
  g.fillStyle=gr; g.beginPath(); g.arc(900,800,125,0,7); g.fill();
  hg.fillStyle='rgba(255,255,255,0.5)'; hg.beginPath(); hg.arc(866,764,9,0,7); hg.fill();
  g.fillStyle='#ffffff'; g.font='bold 210px sans-serif'; g.fillText('AUREA', 90, 300);
  g.fillStyle='#101010'; g.strokeStyle='#ffffff'; g.lineWidth=3; g.font='bold 64px serif'; g.strokeText('Motion Graphics 2026', 100, 400); g.fillText('Motion Graphics 2026', 100, 400);
  g.fillStyle='#ffffff'; g.font='22px sans-serif'; g.fillText('The quick brown fox jumps over the lazy dog 0123456789', 100, 450);
  g.font='12px sans-serif'; for (let k=0;k<3;k++) g.fillText('Fine print line '+(k+1)+' - small detail must stay crisp after any effect at 1:1 scale.', 100, 478+k*15);
  g.fillStyle='#202020'; g.fillRect(1480,690,400,330);
  for (let y=0;y<330;y+=40) for (let x=0;x<400;x+=40) if (((x+y)/40)%2===0){ g.fillStyle='#3a3a3a'; g.fillRect(1480+x,690+y,40,40); }
  g.strokeStyle='#ffffff'; g.lineWidth=1;
  for (let x=0;x<=400;x+=10){ g.globalAlpha = x%50===0?1:0.5; g.beginPath(); g.moveTo(1480.5+x,690); g.lineTo(1480.5+x,1020); g.stroke(); }
  for (let y=0;y<=330;y+=10){ g.globalAlpha = y%50===0?1:0.5; g.beginPath(); g.moveTo(1480,690.5+y); g.lineTo(1880,690.5+y); g.stroke(); }
  g.globalAlpha=1;
  g.strokeStyle='#00e0ff'; g.lineWidth=2; g.beginPath(); for (let k=0;k<12;k++){ g.moveTo(1500,700+k*27); g.lineTo(1860,712+k*27); } g.stroke();
  g.strokeStyle='#ff3070'; g.beginPath(); g.arc(1680,855,120,0,7); g.moveTo(1740,855); g.arc(1680,855,60,0,7); g.stroke();
  const bars=['#c0c0c0','#c0c000','#00c0c0','#00c000','#c000c0','#c00000','#0000c0','#101010'];
  bars.forEach((c,i)=>{ g.fillStyle=c; g.fillRect(560+i*100, 960, 100, 50); });
  gr = g.createLinearGradient(560,0,1360,0); gr.addColorStop(0,'#000'); gr.addColorStop(1,'#fff'); g.fillStyle=gr; g.fillRect(560,1012,800,40);
  g.restore();
  g.save(); g.globalCompositeOperation='destination-out';
  g.fillStyle='rgba(0,0,0,0.5)'; g.beginPath(); g.roundRect(80,560,330,150,24); g.fill();
  g.fillStyle='rgba(0,0,0,1)'; g.beginPath(); g.arc(1180,1080,70,0,7); g.fill();
  g.restore();
  const d = g.getImageData(0,0,W,H).data, hd = hg.getImageData(0,0,W,H).data;
  const out = new Float32Array(W*H*4);
  for (let i=0;i<W*H;i++){
    const a = d[i*4+3]/255; const boost = 1 + 7*(hd[i*4]/255);
    for (let c=0;c<3;c++) out[i*4+c] = srgb2lin(d[i*4+c]/255)*a*boost;
    out[i*4+3] = a;
  }
  return out;
}
function makePanoImage(){  // synthetic equirectangular 360 scene (sky, sun, clouds, pillars, labels, checker floor)
  const cv = document.createElement('canvas'); cv.width=W; cv.height=H; const g = cv.getContext('2d');
  const R = rng(11);
  const sk = g.createLinearGradient(0,0,0,H/2); sk.addColorStop(0,'#16305e'); sk.addColorStop(0.6,'#4f86c6'); sk.addColorStop(1,'#cfe3f2');
  g.fillStyle = sk; g.fillRect(0,0,W,H/2+1);
  for (let i=0;i<60;i++){ const x=R()*W, y=H*0.12+R()*H*0.3, r=20+R()*70; const cg=g.createRadialGradient(x,y,0,x,y,r);
    cg.addColorStop(0,'rgba(255,255,255,0.55)'); cg.addColorStop(1,'rgba(255,255,255,0)'); g.fillStyle=cg; g.fillRect(x-r*2,y-r,r*4,r*2); }
  const cols=['#e04040','#e0a030','#40b050','#30a0d0','#7050d0','#d050a0','#f0f0f0','#303030'];
  for (let i=0;i<16;i++){ const x=(i+0.25)/16*W, w=W/48, h=H*(0.06+0.16*R()); g.fillStyle=cols[i%8]; g.fillRect(x,H/2-h,w,h);
    g.fillStyle='rgba(255,255,230,0.9)'; for (let k=0;k<6;k++) g.fillRect(x+w*0.2+(k%2)*w*0.35, H/2-h+h*0.1+Math.floor(k/2)*h*0.28, w*0.22, h*0.12); }
  const lab=['FRONT','RIGHT','BACK','LEFT']; g.font='bold '+Math.round(H*0.05)+'px sans-serif'; g.textAlign='center'; g.textBaseline='middle';
  lab.forEach((t,i)=>{ const x=((0.5+i*0.25)%1)*W; g.fillStyle='#ffffff'; g.strokeStyle='#000'; g.lineWidth=6; g.strokeText(t,x,H*0.36); g.fillText(t,x,H*0.36); });
  const id = g.getImageData(0,0,W,H); const d = id.data;
  for (let y=Math.floor(H/2); y<H; y++){ const lat=(0.5-(y+0.5)/H)*Math.PI;
    for (let x=0;x<W;x++){ const lon=((x+0.5)/W-0.5)*2*Math.PI; const dx=Math.cos(lat)*Math.sin(lon), dy=Math.sin(lat), dz=Math.cos(lat)*Math.cos(lon);
      const t=-1/Math.min(dy,-1e-4); const px=dx*t, pz=dz*t; const c=((Math.floor(px)+Math.floor(pz))&1);
      const fog=Math.min(t/40,1); const base=c?[200,190,170]:[70,90,60]; const fg=[205,222,232];
      const i=(y*W+x)*4; for (let k=0;k<3;k++) d[i+k]=base[k]*(1-fog)+fg[k]*fog; d[i+3]=255; } }
  g.putImageData(id,0,0);
  const out = new Float32Array(W*H*4); const sx=W*(0.5+40/360), sy=H*(0.5-25/180);
  for (let y=0;y<H;y++) for (let x=0;x<W;x++){ const i=y*W+x; const rr=Math.hypot(x-sx,(y-sy)); const sun=rr<H*0.025?8:Math.exp(-rr/(H*0.04))*1.5;
    for (let c=0;c<3;c++) out[i*4+c]=srgb2lin(d[i*4+c]/255)+sun*(c==2?0.8:1.0); out[i*4+3]=1; }
  return out;
}
let IMG = makeTestImage();
const IMG_TEST = IMG;
function makeTextImage(){  // text-only layer (transparent background) for extrusion / bevel effects
  const cv = document.createElement('canvas'); cv.width=W; cv.height=H; const g = cv.getContext('2d');
  g.clearRect(0,0,W,H);
  const gr = g.createLinearGradient(0, 300, 0, 780); gr.addColorStop(0, '#ffd34d'); gr.addColorStop(1, '#ff5a1f');
  g.fillStyle = gr; g.font = 'bold 420px sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
  if (window.__TEXTLINES) {
    g.font = 'bold 150px sans-serif';
    g.fillText('Motion Design', W/2, H/2 - 190); g.fillText('in every frame', W/2, H/2 + 10); g.fillText('2026 jq', W/2, H/2 + 210);
  } else g.fillText('VX 3D', W/2, H/2 + 10);
  const d = g.getImageData(0,0,W,H).data; const out = new Float32Array(W*H*4);
  for (let i=0;i<W*H;i++){ const a = d[i*4+3]/255; for (let c=0;c<3;c++) out[i*4+c] = srgb2lin(d[i*4+c]/255)*a; out[i*4+3] = a; }
  return out;
}
function compile(gl, type, src){
  const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
  if(!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
    const log = gl.getShaderInfoLog(s) || ''; const m = /0:(\d+)/.exec(log);
    let ctx=''; if (m){ const ln=+m[1]; ctx = src.split('\n').slice(Math.max(0,ln-3), ln+1).join('\n'); }
    throw new Error(log + '\n' + ctx);
  }
  return s;
}
const VS = `#version 300 es
in vec2 p; out vec2 v_uv; void main(){ v_uv = p*0.5+0.5; gl_Position = vec4(p,0,1); }`;
function header(m, inputs, passIndex){
  const L = ['#version 300 es','precision highp float;','precision highp int;','precision highp sampler2D;','#define AUREA_PLUGIN 1',
    '#define AUREA_PASS_INDEX '+passIndex,'#define AUREA_PASS_COUNT '+m.passes.length,'#define AUREA_COLOR_SRGB 0',
    'in vec2 v_uv;','out vec4 o_color;','uniform sampler2D aurea_source;'];
  for (const n of inputs) L.push('uniform sampler2D '+n+';');
  const texNames = Object.keys(m.textures||{});
  for (const n of texNames) L.push('uniform sampler2D '+n+';');
  L.push('#define getFile(n) n', '#define AUREA_TEXTURE_COUNT '+texNames.length);
  let slot = 0, nLayer = 0; const mac = [], fns = [], layerImgs = [];
  for (const p of m.params){
    const t = p.type, id = p.id;
    if (['float','int','bool','enum','angle'].includes(t)) { mac.push(`#define ${id} (aurea.params[${slot}].x)`); slot++; }
    else if (t==='color') { mac.push(`#define ${id} (aurea.params[${slot}])`); slot++; }
    else if (t==='point') { mac.push(`#define ${id} (aurea.params[${slot}].xy)`); slot++; }
    else if (t==='layer') { mac.push(`#define ${id} ${nLayer}`); nLayer++; slot++; }
    else if (t==='curve') { fns.push(`float ${id}(float q_t){ return q_t; }`); slot+=16; }
    else if (t==='gradient') { fns.push(`vec4 ${id}(float q_t){ return vec4(vec3(q_t),1.0); }`); slot+=32; }
    else if (t==='layerImage') { L.push('uniform sampler2D '+id+';'); mac.push(`#define ${id}_connected ${window.__DEST ? 'true' : 'false'}`); layerImgs.push(id); }
  }
  const n = Math.max(slot,1);
  const is3d = m.kind === 'shader3d';
  L.push(`struct AureaBlock { vec4 resolution; vec4 time; vec4 layer; vec4 region; vec4 params[${n}];${is3d?' vec4 camera; vec4 lens; vec4 comp; vec4 camR; vec4 camD; vec4 camF; vec4 layerPos[8]; vec4 layerInfo[8]; vec4 layerAx[24];':''} };`);
  L.push('uniform AureaBlock aurea;');
  if ((m.uses||[]).includes('history')) { L.push('uniform sampler2D aurea_history;','#define AUREA_HISTORY 1'); }
  for (const b of (m.buffers||[])) { const bw = Math.min(b.count, 1024);
    L.push(`uniform highp sampler2D aurea_buf_${b.name};`,
      `vec4 aurea_load_${b.name}(uint i){ int q = int(i); return texelFetch(aurea_buf_${b.name}, ivec2(q % ${bw}, q / ${bw}), 0); }`); }
  if (m.buffers && !window.__CPASS) L.push('#define AUREA_COMPUTE_VALID 1');
  if (window.__CPASS) { const c = window.__CPASS;
    L.push('int q_idx; bool q_st_has; vec4 q_st_val;', 'uniform float u_sim_t; uniform float u_sim_dt; uniform int u_sim_step; uniform bool u_sim_reset;',
      '#define AUREA_SIM_TIME u_sim_t', '#define AUREA_SIM_DT u_sim_dt', '#define AUREA_SIM_STEP u_sim_step', '#define AUREA_SIM_RESET u_sim_reset');
    for (const b of m.buffers) L.push(b.name === c.target
      ? `void aurea_store_${b.name}(uint i, vec4 v){ if (int(i) == q_idx) { q_st_val = v; q_st_has = true; } }`
      : `void aurea_store_${b.name}(uint i, vec4 v){ }`); }
  L.push(...mac, ...fns);
  L.push('const float AUREA_PI = 3.14159265358979;',
    'float aurea_srgb_to_linear(float x){ return x <= 0.04045 ? x/12.92 : pow((x+0.055)/1.055, 2.4); }',
    'vec3 aurea_srgb_to_linear(vec3 x){ return vec3(aurea_srgb_to_linear(x.r),aurea_srgb_to_linear(x.g),aurea_srgb_to_linear(x.b)); }',
    'float aurea_linear_to_srgb(float x){ return x <= 0.0031308 ? x*12.92 : 1.055*pow(x,1.0/2.4)-0.055; }',
    'vec3 aurea_linear_to_srgb(vec3 x){ return vec3(aurea_linear_to_srgb(x.r),aurea_linear_to_srgb(x.g),aurea_linear_to_srgb(x.b)); }',
    'float aurea_luma(vec3 c){ return dot(c, vec3(0.2126,0.7152,0.0722)); }',
    'vec4 aurea_unpremultiply(vec4 c){ return c.a > 0.0 ? vec4(c.rgb/c.a, c.a) : vec4(0.0); }',
    'vec4 aurea_premultiply(vec4 c){ return vec4(c.rgb*c.a, c.a); }',
    'float aurea_hash(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }',
    'vec2 aurea_px_to_uv(vec2 px){ return px * aurea.layer.zw * aurea.resolution.zw; }',
    'vec2 aurea_uv_to_px(vec2 uv){ return uv * aurea.resolution.xy / aurea.layer.zw; }',
    'vec2 aurea_layer_uv(vec2 uv){ return (aurea.region.xy + uv*aurea.region.zw) / aurea.layer.xy; }',
    'vec2 aurea_uv_from_layer(vec2 p){ return (p*aurea.layer.xy - aurea.region.xy) / aurea.region.zw; }',
    'vec4 cc_border_tex(sampler2D s, vec2 c){ return (c.x<0.0||c.y<0.0||c.x>1.0||c.y>1.0) ? vec4(0.0) : texture(s,c); }');
  if (is3d) { L.push('#define AUREA_SCENE3D 1',
    'vec2 aurea_comp_px(vec2 uv){ return aurea.region.xy + uv*aurea.region.zw; }',
    'vec3 aurea_camera_position(){ return aurea.camera.xyz; }',
    'vec3 aurea_camera_right(){ return aurea.camR.xyz; }', 'vec3 aurea_camera_down(){ return aurea.camD.xyz; }',
    'vec3 aurea_camera_forward(){ return aurea.camF.xyz; }',
    'void aurea_ray(vec2 uv, out vec3 ro, out vec3 rd){ ro = aurea.camera.xyz; vec2 q = aurea_comp_px(uv) - aurea.comp.xy*0.5; rd = normalize(aurea.camR.xyz*q.x + aurea.camD.xyz*q.y + aurea.camF.xyz*aurea.lens.w); }',
    'vec3 aurea_world_to_view(vec3 p){ vec3 v = p - aurea.camera.xyz; return vec3(dot(v,aurea.camR.xyz), dot(v,aurea.camD.xyz), dot(v,aurea.camF.xyz)); }',
    'vec3 aurea_world_to_comp(vec3 p){ vec3 v = aurea_world_to_view(p); return vec3(v.xy*aurea.lens.w/max(abs(v.z),1e-4)*sign(v.z) + aurea.comp.xy*0.5, v.z); }',
    'bool aurea_layer_valid(int i){ return aurea.layerPos[i].w > 0.5; }',
    'vec3 aurea_layer_position(int i){ return aurea.layerPos[i].xyz; }',
    'vec3 aurea_layer_axis(int i, int a){ return aurea.layerAx[i*3+a].xyz; }',
    'mat4 aurea_layer_matrix(int i){ return mat4(vec4(aurea.layerAx[i*3].xyz,0.0), vec4(aurea.layerAx[i*3+1].xyz,0.0), vec4(aurea.layerAx[i*3+2].xyz,0.0), vec4(aurea.layerPos[i].xyz,1.0)); }',
    'int aurea_layer_kind(int i){ return int(aurea.layerInfo[i].x); }',
    'float aurea_layer_fov(int i){ return aurea.layerInfo[i].y; }');
    if (m.sceneDepth) L.push('uniform sampler2D aurea_depth_tex;', 'uniform float aurea_depth_on;', '#define AUREA_DEPTH_VALID (aurea_depth_on > 0.5)',
      'const float AUREA_DEPTH_SKY = 1e20;', 'float aurea_depth(vec2 uv){ float d = texture(aurea_depth_tex, uv).r; return d <= 0.0 ? AUREA_DEPTH_SKY : d; }',
      'vec3 aurea_world_pos(vec2 uv){ vec3 o, d; aurea_ray(uv, o, d); float z = aurea_depth(uv); return z >= AUREA_DEPTH_SKY ? vec3(0.0) : o + d*z; }',
      'vec3 aurea_normal(vec2 uv){ vec3 p = aurea_world_pos(uv); return normalize(cross(dFdx(p), dFdy(p))); }');
  }
  return {src: L.join('\n') + '\n', layerImgs, texNames};
}
function loadImage(b64){ return new Promise((res, rej) => { const im = new Image(); im.onload = () => res(im); im.onerror = rej; im.src = 'data:image/png;base64,' + b64; }); }
window.renderPlugin = async function(pl, TIME, overrides){
  window.__PROF = (overrides && overrides.__prof) ? [] : null;
  window.__TEXTLINES = !!(overrides && overrides.__textlines);
  IMG = (overrides && overrides.__text) ? makeTextImage() : ((overrides && overrides.__pano) ? makePanoImage() : IMG_TEST);
  const t0 = performance.now();
  const m = pl.manifest;
  const margin = Math.min(m.margin||0, MARGIN_CAP);
  const RW = W + 2*margin, RH = H + 2*margin;
  const cv = document.createElement('canvas'); cv.width = RW; cv.height = RH;
  const gl = cv.getContext('webgl2', {premultipliedAlpha:false, preserveDrawingBuffer:true, antialias:false});
  gl.getExtension('EXT_color_buffer_float'); gl.getExtension('OES_texture_float_linear');
  function makeData(shx, shy){  // the test layer placed in the region, optionally moved by (shx, shy) px
    const d = new Float32Array(RW*RH*4);
    for (let y=0;y<H;y++){ const ty = y + margin + shy; if (ty < 0 || ty >= RH) continue;
      for (let x=0;x<W;x++){ const tx = x + margin + shx; if (tx < 0 || tx >= RW) continue;
        const si = (y*W + x)*4, di = (ty*RW + tx)*4; d[di]=IMG[si]; d[di+1]=IMG[si+1]; d[di+2]=IMG[si+2]; d[di+3]=IMG[si+3]; } }
    return d;
  }
  const data = makeData(0, 0);
  function tex(w,h,d){ const t=gl.createTexture(); gl.activeTexture(gl.TEXTURE15); gl.bindTexture(gl.TEXTURE_2D,t);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA32F,w,h,0,gl.RGBA,gl.FLOAT,d);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE); return t; }
  const srcTex = tex(RW,RH,data);
  window.__DEST = !!(overrides && (overrides.__dest || overrides.__prevdest));
  let dstTex = srcTex;
  if (window.__DEST) {  // destination layer: the test image mirrored, colours rotated, made opaque
    const d = new Float32Array(W*H*4);
    for (let y=0;y<H;y++) for (let x=0;x<W;x++) {
      const si = (y*W + (W-1-x))*4, di = (y*W + x)*4, a = IMG[si+3];
      d[di] = IMG[si+2] + (1-a)*0.03; d[di+1] = IMG[si] + (1-a)*0.01; d[di+2] = IMG[si+1] + (1-a)*0.06; d[di+3] = 1;
    }
    dstTex = tex(W,H,d);
  }
  const pkg = {};
  for (const [name, spec0] of Object.entries(m.textures||{})){
    const spec = typeof spec0 === 'string' ? {file: spec0} : spec0;
    const im = await loadImage(pl.files[spec.file]);
    const t = gl.createTexture(); gl.activeTexture(gl.TEXTURE15); gl.bindTexture(gl.TEXTURE_2D, t);
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    const srgb = (spec.colorSpace||'color') === 'color';
    gl.texImage2D(gl.TEXTURE_2D, 0, srgb ? gl.SRGB8_ALPHA8 : gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, im);
    const f = spec.filter === 'nearest' ? gl.NEAREST : gl.LINEAR;
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,f); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,f);
    const wr = spec.wrap === 'repeat' ? gl.REPEAT : (spec.wrap === 'mirror' ? gl.MIRRORED_REPEAT : gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,wr); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,wr);
    pkg[name] = t;
  }
  const vb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, vb);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1,1,-1,-1,1,1,1]), gl.STATIC_DRAW);
  const targets = {};
  const ANIM = (overrides && overrides.__anim) || {};
  function animAt(keys, tm){  // keys [[t, v...], ...], eased (smoothstep) between keys
    if (tm <= keys[0][0]) return keys[0].slice(1);
    for (let k = 0; k + 1 < keys.length; k++) { const a = keys[k], b = keys[k+1];
      if (tm <= b[0]) { let u = (tm - a[0]) / Math.max(b[0] - a[0], 1e-6); u = u*u*(3-2*u); return a.slice(1).map((v, j) => v + (b[j+1] - v)*u); } }
    return keys[keys.length-1].slice(1);
  }
  function paramVals(tm){
  const vals = [];
  for (const p of m.params){
    const t=p.type; let d = p.default;
    if (p.id==='completion') d = 50;
    if (overrides && p.id in overrides) d = overrides[p.id];
    if (ANIM[p.id]) { const v = animAt(ANIM[p.id], tm); d = t === 'point' ? v : v[0]; }
    if (['float','int','angle'].includes(t)) { let v = d===undefined ? (t==='angle'?0:(p.min||0)) : d; if (t==='angle') v = v*Math.PI/180; vals.push([v,0,0,0]); }
    else if (t==='bool') vals.push([d?1:0,0,0,0]);
    else if (t==='enum') vals.push([d||0,0,0,0]);
    else if (t==='color') vals.push(hexColor(d||'#FFFFFF'));
    else if (t==='point') { const pt=d||[0.5,0.5]; vals.push([(pt[0]*W + margin)/RW, (pt[1]*H + margin)/RH, 0, 0]); }
    else if (t==='layer') vals.push([0,0,0,0]);
    else if (t==='curve') { for(let k=0;k<16;k++) vals.push([0,0,0,0]); }
    else if (t==='gradient') { for(let k=0;k<32;k++) vals.push([0,0,0,0]); }
  }
  if (!vals.length) vals.push([0,0,0,0]);
  return vals;
  }
  let vals = paramVals(TIME);
  // Format 3.2 compute: buffers are RGBA32F textures (1024 elements per row); each compute pass is run once per
  // written buffer as a fragment pass where invocation i is texel i. The simulation runs from t = 0 to TIME at
  // 30 fps x stepsPerFrame with the animated parameter values of each frame.
  const BUF = {};
  if (m.buffers && m.compute) {
    const fbo = gl.createFramebuffer();
    for (const b of m.buffers) { const bw = Math.min(b.count, 1024), bh = Math.ceil(b.count / bw);
      const mk = () => { const t = gl.createTexture(); gl.activeTexture(gl.TEXTURE15); gl.bindTexture(gl.TEXTURE_2D, t);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, bw, bh, 0, gl.RGBA, gl.FLOAT, new Float32Array(bw*bh*4));
        gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST); return t; };
      BUF[b.name] = {cur: mk(), nxt: mk(), bw, bh, count: b.count}; }
    const elements = Math.max(...m.buffers.map(b => b.count));
    const cprogs = [];
    for (const cp of m.compute.passes) { const writes = cp.writes || m.buffers.map(b => b.name); const list = [];
      for (const w of writes) { window.__CPASS = {target: w};
        const hd = header(m, [], 0); window.__CPASS = null;
        const n = cp.elements || elements; const bw = BUF[w].bw;
        const fs = hd.src + pl.sources[cp.shader] + `\nvoid main(){ ivec2 c = ivec2(gl_FragCoord.xy); q_idx = c.y*${bw} + c.x; q_st_has = false;
 q_st_val = aurea_load_${w}(uint(min(q_idx, ${BUF[w].count - 1}))); if (q_idx < ${n}) aurea_compute(uint(q_idx)); o_color = q_st_val; }\n`;
        const prog = gl.createProgram(); gl.attachShader(prog, compile(gl, gl.VERTEX_SHADER, VS));
        try { gl.attachShader(prog, compile(gl, gl.FRAGMENT_SHADER, fs)); } catch(e) { throw new Error(cp.shader + ': ' + e.message); }
        gl.linkProgram(prog); if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(cp.shader + ' link: ' + gl.getProgramInfoLog(prog));
        list.push([w, prog]); }
      cprogs.push(list); }
    const spf = m.compute.stepsPerFrame || 1, nf = Math.round(TIME*30) + 1;
    let step = 0;
    for (let f = 0; f < nf; f++) { const fv = paramVals(f/30);
      for (let s = 0; s < spf; s++, step++) {
        for (const list of cprogs) {
          for (const [w, prog] of list) { gl.useProgram(prog);
            const loc = gl.getAttribLocation(prog,'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc,2,gl.FLOAT,false,0,0);
            const u = n => gl.getUniformLocation(prog, n);
            gl.uniform4fv(u('aurea.params'), new Float32Array(fv.flat()));
            gl.uniform1f(u('u_sim_t'), f/30 + s/(30*spf)); gl.uniform1f(u('u_sim_dt'), 1/(30*spf));
            gl.uniform1i(u('u_sim_step'), step); gl.uniform1i(u('u_sim_reset'), step === 0 ? 1 : 0);
            let unit = 0; for (const b of m.buffers) { const l = u('aurea_buf_' + b.name); if (l === null) continue;
              gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, BUF[b.name].cur); gl.uniform1i(l, unit); unit++; }
            gl.bindFramebuffer(gl.FRAMEBUFFER, fbo); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, BUF[w].nxt, 0);
            gl.viewport(0, 0, BUF[w].bw, BUF[w].bh); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); }
          for (const [w] of list) { const B = BUF[w]; [B.cur, B.nxt] = [B.nxt, B.cur]; } } } }
    gl.deleteFramebuffer(fbo);
  }
  const progs = [];
  const bindLater = [];
  // Scene camera: AE default camera (z = 0 plane 1:1), optionally orbited about the comp centre (__cam = [rx, ry, zoom]).
  const CAM = (() => { const focal = W*1.3889; const c = overrides && overrides.__cam;
    const rx = c ? c[0]*Math.PI/180 : 0, ry = c ? c[1]*Math.PI/180 : 0, dist = focal*(c && c[2] ? c[2] : 1);
    const f = [Math.sin(ry)*Math.cos(rx), Math.sin(rx), Math.cos(ry)*Math.cos(rx)];
    const r = [Math.cos(ry), 0, -Math.sin(ry)];
    const d = [f[1]*r[2]-f[2]*r[1], f[2]*r[0]-f[0]*r[2], f[0]*r[1]-f[1]*r[0]];
    return {focal, f, r, d, pos: [W/2 - f[0]*dist, H/2 - f[1]*dist, -f[2]*dist], layer: c ? 1 : 0}; })();
  // Linked layers (__layers = [[x, y, z, kind], ...] in comp px; kind 6 null, 8 camera, 9 light).
  const LAYERS = (overrides && overrides.__layers) || [];
  // Synthetic scene depth (__depth): a floor plane at y = 0.8 H seen by the camera, sky elsewhere.
  let DEPTH = null;
  if (overrides && overrides.__depth) { const d = new Float32Array(RW*RH*4);
    for (let y=0;y<RH;y++) for (let x=0;x<RW;x++) { const px=x-margin, py=y-margin; const qx=px-W/2, qy=py-H/2;
      const rd=[CAM.r[0]*qx+CAM.d[0]*qy+CAM.f[0]*CAM.focal, CAM.r[1]*qx+CAM.d[1]*qy+CAM.f[1]*CAM.focal, CAM.r[2]*qx+CAM.d[2]*qy+CAM.f[2]*CAM.focal];
      const ln=Math.hypot(...rd); const ry=rd[1]/ln; const t = ry>1e-4 ? (H*0.8-CAM.pos[1])/ry : -1;
      d[(y*RW+x)*4] = t>0 ? t : 0; }
    DEPTH = tex(RW, RH, d); }
  let liTex = null;
  function runPasses(srcTex, histTex, TIME){
  let outTex = null;
  for (let idx = 0; idx < m.passes.length; idx++){
    const ps = m.passes[idx];
    const scale = ps.scale||1; const pw = Math.max(1, Math.round(RW*scale)), ph = Math.max(1, Math.round(RH*scale));
    const inputs = Object.keys(ps.inputs||{});
    const hd = header(m, inputs, idx);
    let body = pl.sources[ps.shader];
    body = body.replace(/\btexture\s*\(/g, 'cc_border_tex(');
    const fs = hd.src + body + '\nvoid main(){ o_color = aurea_main(v_uv); }\n';
    const tc0 = performance.now();
    const prog = gl.createProgram();
    gl.attachShader(prog, compile(gl, gl.VERTEX_SHADER, VS));
    try { gl.attachShader(prog, compile(gl, gl.FRAGMENT_SHADER, fs)); } catch(e) { throw new Error(ps.shader + ': ' + e.message); }
    gl.linkProgram(prog);
    if(!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(ps.shader + ' link: ' + gl.getProgramInfoLog(prog));
    const tc1 = performance.now();
    gl.useProgram(prog);
    const loc = gl.getAttribLocation(prog,'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc,2,gl.FLOAT,false,0,0);
    const u = n => gl.getUniformLocation(prog, n);
    gl.uniform4f(u('aurea.resolution'), pw, ph, 1/pw, 1/ph);
    gl.uniform4f(u('aurea.time'), TIME, TIME*30, 30, 0);
    gl.uniform4f(u('aurea.layer'), W, H, pw/RW, ph/RH);
    gl.uniform4f(u('aurea.region'), -margin, -margin, RW, RH);
    gl.uniform4fv(u('aurea.params'), new Float32Array(vals.flat()));
    if (m.kind==='shader3d') {
      gl.uniform4f(u('aurea.camera'), CAM.pos[0], CAM.pos[1], CAM.pos[2], CAM.layer);
      gl.uniform4f(u('aurea.lens'), 2*Math.atan(H/2/CAM.focal), 1, W/H, CAM.focal); gl.uniform4f(u('aurea.comp'), W, H, 1/W, 1/H);
      gl.uniform4f(u('aurea.camR'), ...CAM.r, 0); gl.uniform4f(u('aurea.camD'), ...CAM.d, 0); gl.uniform4f(u('aurea.camF'), ...CAM.f, 0);
      for (let i = 0; i < 8; i++) { const L = LAYERS[i];
        gl.uniform4f(u(`aurea.layerPos[${i}]`), L ? L[0] : 0, L ? L[1] : 0, L ? L[2] : 0, L ? 1 : 0);
        gl.uniform4f(u(`aurea.layerInfo[${i}]`), L ? L[3] : 0, L ? 0.8 : 0, 1, 0);
        const ax = L && L[4] ? L[4] : [[1,0,0],[0,1,0],[0,0,1]];
        for (let a = 0; a < 3; a++) gl.uniform4f(u(`aurea.layerAx[${i*3+a}]`), ax[a][0], ax[a][1], ax[a][2], 0); }
      if (m.sceneDepth) { const dl = u('aurea_depth_on'); if (dl !== null) gl.uniform1f(dl, DEPTH ? 1 : 0); if (DEPTH) bindLater.push(['aurea_depth_tex', DEPTH]); }
    }
    let unit = 0;
    const bind = (name, t) => { const l = u(name); if (l===null) return; gl.activeTexture(gl.TEXTURE0+unit); gl.bindTexture(gl.TEXTURE_2D,t); gl.uniform1i(l,unit); unit++; };
    bind('aurea_source', srcTex);
    for (const n of inputs) { const tn = ps.inputs[n]; if (!(tn in targets) && tn !== 'source') throw new Error(ps.shader+': input '+tn+' not rendered yet'); bind(n, tn==='source' ? srcTex : targets[tn]); }
    for (const n of hd.texNames) bind(n, pkg[n]);
    for (const n of hd.layerImgs) bind(n, liTex || dstTex);
    bind('aurea_history', histTex);
    for (const bn in BUF) bind('aurea_buf_' + bn, BUF[bn].cur);
    for (const [bn, bt] of bindLater) bind(bn, bt); bindLater.length = 0;
    const t = tex(pw, ph, null);
    const fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
    gl.viewport(0,0,pw,ph); gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
    if (window.__PROF) { gl.readPixels(0,0,1,1,gl.RGBA,gl.FLOAT,new Float32Array(4)); window.__PROF.push((ps.target||'final') + ' compile ' + Math.round(tc1-tc0) + ' draw ' + Math.round(performance.now()-tc1)); }
    gl.deleteFramebuffer(fb); gl.deleteProgram(prog);
    if (ps.target) { if (targets[ps.target]) gl.deleteTexture(targets[ps.target]); targets[ps.target] = t; } else outTex = t;
  }
  return outTex;
  }
  let outTex;
  const mo = overrides && overrides.__motion;
  if (mo && (m.uses||[]).includes('history')) {
    // Frame sequence: the layer moves by (dx, dy) px per frame, the history is the previous output.
    const [dx, dy, nf] = mo; let hist = null; let prevSt = null;
    for (let f = 0; f < nf; f++) {
      const k = f - (nf - 1);
      const st = tex(RW, RH, makeData(Math.round(dx*k), Math.round(dy*k)));
      // --prevdest: layer inputs are the previous source frame (a layer offset by one frame in the comp)
      if (overrides.__prevdest) liTex = prevSt || st;
      const o = runPasses(st, hist || st, TIME + k/30);
      if (hist) gl.deleteTexture(hist);
      if (prevSt) gl.deleteTexture(prevSt);
      prevSt = (f < nf - 1) ? st : null;
      hist = o; outTex = o;
    }
  } else {
    outTex = runPasses(srcTex, srcTex, TIME);
  }
  const DFS = `#version 300 es
precision highp float; in vec2 v_uv; out vec4 o; uniform sampler2D s; uniform vec2 sz;
void main(){ vec4 c = texture(s, vec2(v_uv.x, 1.0 - v_uv.y)); vec2 q = floor(v_uv*sz/16.0); float ck = mod(q.x+q.y,2.0)<1.0?0.18:0.28;
 if (isnan(c.r+c.g+c.b+c.a) || isinf(c.r+c.g+c.b+c.a)) { o = vec4(1,0,1,1); return; }
 vec3 lin = c.rgb + vec3(ck*ck)*(1.0-clamp(c.a,0.0,1.0)); vec3 sr = mix(lin*12.92, 1.055*pow(max(lin,0.0),vec3(1.0/2.4))-0.055, step(0.0031308, lin));
 o = vec4(sr, 1.0); }`;
  const dp = gl.createProgram();
  gl.attachShader(dp, compile(gl, gl.VERTEX_SHADER, VS));
  gl.attachShader(dp, compile(gl, gl.FRAGMENT_SHADER, DFS)); gl.linkProgram(dp); gl.useProgram(dp);
  const l2 = gl.getAttribLocation(dp,'p'); gl.enableVertexAttribArray(l2); gl.vertexAttribPointer(l2,2,gl.FLOAT,false,0,0);
  gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0,0,RW,RH);
  gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, outTex); gl.uniform1i(gl.getUniformLocation(dp,'s'),0);
  gl.uniform2f(gl.getUniformLocation(dp,'sz'), RW, RH);
  gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
  const url = cv.toDataURL('image/png');
  const lose = gl.getExtension('WEBGL_lose_context'); if (lose) lose.loseContext();
  return {url, margin, ms: Math.round(performance.now() - t0), prof: window.__PROF};
};
window.__ready = true;
</script></body></html>"""

RUNNER = r"""
const { chromium } = require('playwright');
const fs = require('fs'); const path = require('path');
(async () => {
  const [page_html, plist, outdir, time, overrides] = process.argv.slice(2);
  const plugins = JSON.parse(fs.readFileSync(plist, 'utf8'));
  const ov = JSON.parse(overrides);
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--js-flags=--max-old-space-size=8192'] });
  const page = await browser.newPage({ viewport: { width: 400, height: 300 }, deviceScaleFactor: 1 });
  page.setDefaultTimeout(900000);
  page.on('console', m => console.log('console:', m.text()));
  await page.goto('file://' + page_html);
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 120000 });
  for (const f of plugins) {
    const pl = JSON.parse(fs.readFileSync(f, 'utf8'));
    const slug = path.basename(f, '.json');
    try {
      const r = await page.evaluate(([pl, t, ov]) => window.renderPlugin(pl, t, ov), [pl, parseFloat(time), ov]);
      fs.writeFileSync(path.join(outdir, slug + '.png'), Buffer.from(r.url.split(',')[1], 'base64'));
      console.log('OK', slug, r.ms + 'ms', 'margin', r.margin); if (r.prof) console.log(r.prof.join('\n'));
    } catch (e) {
      console.log('ERROR', slug, String(e.message).slice(0, 3000));
    }
  }
  await browser.close();
})();
"""

CROPS = {  # name: (x, y, w, h) in layer px
    "sun": (1110, 200, 480, 360),
    "text": (80, 120, 480, 360),
    "grid": (1440, 670, 480, 360),
    "ramp": (540, 760, 480, 300),
}


def sheet(outdir, slugs, names, path, cols=4, tw=480):
    from PIL import Image, ImageDraw
    th = int(tw * H / W)
    rows = (len(slugs) + cols - 1) // cols
    img = Image.new("RGB", (cols * tw, rows * (th + 18)), (24, 24, 24))
    d = ImageDraw.Draw(img)
    for i, s in enumerate(slugs):
        p = outdir / f"{s}.png"
        x, y = (i % cols) * tw, (i // cols) * (th + 18)
        if p.exists():
            im = Image.open(p)
            mg = (im.width - W) // 2
            im = im.crop((mg, mg, mg + W, mg + H)).resize((tw, th), Image.LANCZOS)
            img.paste(im, (x, y))
        else:
            d.rectangle((x, y, x + tw - 1, y + th - 1), outline=(200, 40, 40))
        d.text((x + 4, y + th + 2), names.get(s, s), fill=(220, 220, 220))
    img.save(path, quality=90)


def crops(outdir, slug):
    from PIL import Image
    p = outdir / f"{slug}.png"
    if not p.exists():
        return
    im = Image.open(p)
    mg = (im.width - W) // 2
    parts = [im.crop((mg + x, mg + y, mg + x + w, mg + y + h)) for (x, y, w, h) in CROPS.values()]
    out = Image.new("RGB", (sum(c.width for c in parts), max(c.height for c in parts)), (0, 0, 0))
    x = 0
    for c in parts:
        out.paste(c, (x, 0))
        x += c.width
    (outdir / "crops").mkdir(exist_ok=True)
    out.save(outdir / "crops" / f"{slug}.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    ap.add_argument("--time", type=float, default=1.0)
    ap.add_argument("--suite", default="cycore")
    ap.add_argument("--out")
    ap.add_argument("--set", default="", help="param overrides: id=value,id=value (numbers or true/false)")
    ap.add_argument("--sheet", help="contact sheet path (jpg)")
    ap.add_argument("--tag", default="", help="suffix appended to output file names")
    ap.add_argument("--prof", action="store_true", help="print compile and draw time per pass")
    ap.add_argument("--text", action="store_true", help="use a text-only transparent source layer")
    ap.add_argument("--lines", action="store_true", help="with --text: three lines of text instead of one word")
    ap.add_argument("--dest", action="store_true", help="connect layerImage params to a destination test image")
    ap.add_argument("--prevdest", action="store_true", help="with --motion: layerImage params get the previous source frame")
    ap.add_argument("--motion", help="dx,dy,frames: for history effects, render a sequence where the layer moves")
    ap.add_argument("--cam", help="rx,ry[,zoom]: orbit the scene camera (degrees) for shader3d effects")
    ap.add_argument("--layers", help="x,y,z,kind;...: linked layers in comp px (kind 6 null, 8 camera, 9 light)")
    ap.add_argument("--anim", help="keyframes: id=t:v[:v2]/t:v...;id2=... (smoothstep between keys; points take x:y)")
    ap.add_argument("--pano", action="store_true", help="use a synthetic equirectangular 360 source")
    ap.add_argument("--depth", action="store_true", help="synthetic scene depth (floor plane) for sceneDepth effects")
    args = ap.parse_args()
    outdir = (Path(args.out) if args.out else ROOT / args.suite / "_preview").resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    src = ROOT / args.suite / "src"
    wanted = args.only.split(",") if args.only else None
    folders = sorted(p for p in src.iterdir() if p.is_dir()) if not wanted else [src / w for w in wanted]
    work = outdir / "_work"
    work.mkdir(exist_ok=True)
    lists, names, slugs = [], {}, []
    for folder in folders:
        m = json.loads((folder / "plugin.json").read_text(encoding="utf-8"))
        sources = {p["shader"]: (folder / p["shader"]).read_text(encoding="utf-8") for p in m["passes"]}
        for p in (m.get("compute") or {}).get("passes", []):
            sources[p["shader"]] = (folder / p["shader"]).read_text(encoding="utf-8")
        files = {}
        for spec in (m.get("textures") or {}).values():
            f = spec if isinstance(spec, str) else spec["file"]
            files[f] = base64.b64encode((folder / f).read_bytes()).decode()
        slug = folder.name + args.tag
        (work / f"{slug}.json").write_text(json.dumps({"manifest": m, "sources": sources, "files": files}))
        lists.append(str(work / f"{slug}.json"))
        names[slug] = m["name"]["en"]
        slugs.append(slug)
    ov = {}
    for kv in filter(None, args.set.split(",")):
        k, v = kv.split("=")
        ov[k] = (True if v == "true" else False if v == "false" else [float(c) for c in v.split(":")] if ":" in v
                 else v if v.startswith("#") else float(v))
    if args.dest:
        ov["__dest"] = True
    if getattr(args, "prevdest", False):
        ov["__prevdest"] = True
    if args.text:
        ov["__text"] = True
    if args.lines:
        ov["__textlines"] = True
    if args.prof:
        ov["__prof"] = True
    if args.pano:
        ov["__pano"] = True
    if args.cam:
        ov["__cam"] = [float(v) for v in args.cam.split(",")]
    if args.layers:
        ov["__layers"] = [[float(v) for v in L.split(",")] for L in args.layers.split(";")]
    if args.depth:
        ov["__depth"] = True
    if args.anim:
        ov["__anim"] = {k: [[float(c) for c in key.split(":")] for key in v.split("/")]
                        for k, v in (item.split("=") for item in args.anim.split(";") if item)}
    if args.motion:
        dx, dy, nf = args.motion.split(",")
        ov["__motion"] = [float(dx), float(dy), int(nf)]
    plist = work / "list.json"
    plist.write_text(json.dumps(lists))
    html = work / "page.html"
    html.write_text(PAGE.replace("__W__", str(W)).replace("__H__", str(H)).replace("__MCAP__", str(MARGIN_CAP)),
                    encoding="utf-8")
    runner = work / "run.js"
    runner.write_text(RUNNER, encoding="utf-8")
    npm_root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    r = subprocess.run(["node", str(runner), str(html), str(plist), str(outdir), str(args.time), json.dumps(ov)],
                       capture_output=True, text=True, timeout=7200, env={**os.environ, "NODE_PATH": npm_root})
    print(r.stdout[-12000:])
    if r.stderr.strip():
        print(r.stderr[-3000:])
    for s in slugs:
        crops(outdir, s)
    if args.sheet:
        sheet(outdir, slugs, names, Path(args.sheet).resolve())
    for f in work.glob("*"):
        f.unlink()
    work.rmdir()
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
