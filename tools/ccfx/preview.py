#!/usr/bin/env python3
"""Render every generated plugin on a test image in headless Chromium (WebGL2).

    python3 tools/ccfx/preview.py [--only slug,slug] [--time 1.0] [--out preview.png]

The passes are translated to GLSL ES 3.00 with an emulated AUREA header, so this
is a visual approximation of what the app renders (linear premultiplied
working space, margins, points, colours and angles converted like the engine).
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent

PAGE = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{margin:0;background:#222;color:#ddd;font:12px sans-serif;display:flex;flex-wrap:wrap;gap:6px;padding:6px}
.c{display:flex;flex-direction:column;align-items:center} canvas{background:#000} .e{color:#f66;max-width:320px;white-space:pre-wrap;font-size:10px}
</style></head><body><script>
const PLUGINS = __PLUGINS__;
const TIME = __TIME__;
const W = 320, H = 200;
const errors = [];
function srgb2lin(c){ return c <= 0.04045 ? c/12.92 : Math.pow((c+0.055)/1.055, 2.4); }
function hexColor(v){
  if (Array.isArray(v)) return [srgb2lin(v[0]), srgb2lin(v[1]), srgb2lin(v[2]), v.length>3?v[3]:1];
  const h = v.replace('#',''); const n = i => parseInt(h.substr(i,2),16)/255;
  return [srgb2lin(n(0)), srgb2lin(n(2)), srgb2lin(n(4)), h.length>=8?n(6):1];
}
function makeTestImage(){
  const cv = document.createElement('canvas'); cv.width=W; cv.height=H; const g = cv.getContext('2d');
  g.clearRect(0,0,W,H);
  g.save(); g.beginPath(); g.roundRect(4,4,W-8,H-8,26); g.clip();
  const gr = g.createLinearGradient(0,0,W,H); gr.addColorStop(0,'#1d4e89'); gr.addColorStop(0.5,'#f2a541'); gr.addColorStop(1,'#c3423f');
  g.fillStyle=gr; g.fillRect(0,0,W,H);
  g.strokeStyle='rgba(255,255,255,0.35)'; g.lineWidth=1;
  for(let x=0;x<W;x+=20){g.beginPath();g.moveTo(x,0);g.lineTo(x,H);g.stroke();}
  for(let y=0;y<H;y+=20){g.beginPath();g.moveTo(0,y);g.lineTo(W,y);g.stroke();}
  g.fillStyle='#55dd88'; g.beginPath(); g.arc(80,70,34,0,7); g.fill();
  g.fillStyle='#ffffff'; g.beginPath(); g.arc(240,130,22,0,7); g.fill();
  g.fillStyle='#111'; g.font='bold 54px sans-serif'; g.fillText('AUREA', 92, 150);
  g.restore();
  return g.getImageData(0,0,W,H).data;
}
const IMG = makeTestImage();
function compile(gl, type, src){
  const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
  if(!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
  return s;
}
const VS = `#version 300 es
in vec2 p; out vec2 v_uv; void main(){ v_uv = p*0.5+0.5; gl_Position = vec4(p,0,1); }`;
function header(m, inputs, passIndex){
  const L = ['#version 300 es','precision highp float;','precision highp int;','#define AUREA_PLUGIN 1',
    '#define AUREA_PASS_INDEX '+passIndex,'#define AUREA_PASS_COUNT '+m.passes.length,'#define AUREA_COLOR_SRGB 0',
    'in vec2 v_uv;','out vec4 o_color;','uniform sampler2D aurea_source;'];
  for (const n of inputs) L.push('uniform sampler2D '+n+';');
  let slot = 0; const mac = [], fns = [], layerImgs = [];
  for (const p of m.params){
    const t = p.type, id = p.id;
    if (['float','int','bool','enum','angle'].includes(t)) { mac.push(`#define ${id} (aurea.params[${slot}].x)`); slot++; }
    else if (t==='color') { mac.push(`#define ${id} (aurea.params[${slot}])`); slot++; }
    else if (t==='point') { mac.push(`#define ${id} (aurea.params[${slot}].xy)`); slot++; }
    else if (t==='layer') { mac.push(`#define ${id} ${slot}`); slot++; }
    else if (t==='curve') { fns.push(`float ${id}(float q_t){ return q_t; }`); slot+=16; }
    else if (t==='gradient') { fns.push(`vec4 ${id}(float q_t){ return vec4(vec3(q_t),1.0); }`); slot+=32; }
    else if (t==='layerImage') { L.push('uniform sampler2D '+id+';'); mac.push(`#define ${id}_connected false`); layerImgs.push(id); }
  }
  const n = Math.max(slot,1);
  const is3d = m.kind === 'shader3d';
  L.push(`struct AureaBlock { vec4 resolution; vec4 time; vec4 layer; vec4 region; vec4 params[${n}];${is3d?' vec4 camera; vec4 lens; vec4 comp;':''} };`);
  L.push('uniform AureaBlock aurea;');
  if ((m.uses||[]).includes('history')) { L.push('uniform sampler2D aurea_history;','#define AUREA_HISTORY 1'); }
  L.push(...mac, ...fns);
  L.push('const float AUREA_PI = 3.14159265358979;',
    'float aurea_srgb_to_linear(float x){ return x <= 0.04045 ? x/12.92 : pow((x+0.055)/1.055, 2.4); }',
    'vec3 aurea_srgb_to_linear(vec3 x){ return vec3(aurea_srgb_to_linear(x.r),aurea_srgb_to_linear(x.g),aurea_srgb_to_linear(x.b)); }',
    'float aurea_linear_to_srgb(float x){ return x <= 0.0031308 ? x*12.92 : 1.055*pow(x,1.0/2.4)-0.055; }',
    'vec3 aurea_linear_to_srgb(vec3 x){ return vec3(aurea_linear_to_srgb(x.r),aurea_linear_to_srgb(x.g),aurea_linear_to_srgb(x.b)); }',
    'float aurea_luma(vec3 c){ return dot(c, vec3(0.2126,0.7152,0.0722)); }',
    'vec4 aurea_unpremultiply(vec4 c){ return c.a > 0.0 ? vec4(c.rgb/c.a, c.a) : vec4(0.0); }',
    'vec4 aurea_premultiply(vec4 c){ return vec4(c.rgb*c.a, c.a); }',
    'vec2 aurea_px_to_uv(vec2 px){ return px * aurea.layer.zw * aurea.resolution.zw; }',
    'vec2 aurea_uv_to_px(vec2 uv){ return uv * aurea.resolution.xy / aurea.layer.zw; }',
    'vec2 aurea_layer_uv(vec2 uv){ return (aurea.region.xy + uv*aurea.region.zw) / aurea.layer.xy; }',
    'vec2 aurea_uv_from_layer(vec2 p){ return (p*aurea.layer.xy - aurea.region.xy) / aurea.region.zw; }',
    'vec4 cc_border_tex(sampler2D s, vec2 c){ return (c.x<0.0||c.y<0.0||c.x>1.0||c.y>1.0) ? vec4(0.0) : texture(s,c); }');
  if (is3d) L.push('#define AUREA_SCENE3D 1',
    'vec2 aurea_comp_px(vec2 uv){ return uv*aurea.comp.xy; }',
    'void aurea_ray(vec2 uv, out vec3 ro, out vec3 rd){ ro = aurea.camera.xyz; vec2 px = uv*aurea.comp.xy; rd = normalize(vec3(px - aurea.comp.xy*0.5, aurea.lens.w)); }',
    'vec3 aurea_camera_position(){ return aurea.camera.xyz; }');
  return {src: L.join('\n') + '\n', layerImgs};
}
function renderPlugin(pl){
  const m = pl.manifest;
  const margin = Math.min(m.margin||0, 60);
  const RW = W + 2*margin, RH = H + 2*margin;
  const box = document.createElement('div'); box.className='c';
  const cv = document.createElement('canvas'); cv.width = RW; cv.height = RH; cv.style.width = (RW)+'px';
  const lab = document.createElement('div'); lab.textContent = m.name.en;
  const shown = document.createElement('canvas'); shown.width = RW; shown.height = RH;
  box.appendChild(shown); box.appendChild(lab); document.body.appendChild(box);
  const gl = cv.getContext('webgl2', {premultipliedAlpha:false, preserveDrawingBuffer:true});
  gl.getExtension('EXT_color_buffer_float'); gl.getExtension('OES_texture_float_linear');
  // source texture (linear, premultiplied) with the transparent margin
  const data = new Float32Array(RW*RH*4);
  for (let y=0;y<H;y++) for(let x=0;x<W;x++){
    const i=(y*W+x)*4, o=((y+margin)*RW + x+margin)*4, a=IMG[i+3]/255;
    data[o]=srgb2lin(IMG[i]/255)*a; data[o+1]=srgb2lin(IMG[i+1]/255)*a; data[o+2]=srgb2lin(IMG[i+2]/255)*a; data[o+3]=a;
  }
  function tex(w,h,d){ const t=gl.createTexture(); gl.activeTexture(gl.TEXTURE15); gl.bindTexture(gl.TEXTURE_2D,t);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA32F,w,h,0,gl.RGBA,gl.FLOAT,d);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE); return t; }
  const srcTex = tex(RW,RH,data);
  const vb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, vb);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1,1,-1,-1,1,1,1]), gl.STATIC_DRAW);
  const targets = {};
  // parameter values
  const vals = [];
  for (const p of m.params){
    const t=p.type, d=(p.id==='completion') ? 50 : p.default;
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
  let outTex = null;
  m.passes.forEach((ps, idx) => {
    const scale = ps.scale||1; const pw = Math.max(1, Math.round(RW*scale)), ph = Math.max(1, Math.round(RH*scale));
    const inputs = Object.keys(ps.inputs||{});
    const hd = header(m, inputs, idx);
    let body = pl.sources[ps.shader];
    body = body.replace(/\btexture\s*\(/g, 'cc_border_tex(');
    const fs = hd.src + body + '\nvoid main(){ o_color = aurea_main(v_uv); }\n';
    const prog = gl.createProgram();
    gl.attachShader(prog, compile(gl, gl.VERTEX_SHADER, VS));
    gl.attachShader(prog, compile(gl, gl.FRAGMENT_SHADER, fs));
    gl.linkProgram(prog);
    if(!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
    gl.useProgram(prog);
    const loc = gl.getAttribLocation(prog,'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc,2,gl.FLOAT,false,0,0);
    const u = n => gl.getUniformLocation(prog, n);
    gl.uniform4f(u('aurea.resolution'), pw, ph, 1/pw, 1/ph);
    gl.uniform4f(u('aurea.time'), TIME, TIME*30, 30, 0);
    gl.uniform4f(u('aurea.layer'), W, H, scale, scale);
    gl.uniform4f(u('aurea.region'), -margin, -margin, RW, RH);
    gl.uniform4fv(u('aurea.params'), new Float32Array(vals.flat()));
    if (m.kind==='shader3d') { gl.uniform4f(u('aurea.camera'), W/2, H/2, -W*1.4, 0); gl.uniform4f(u('aurea.lens'), 0.8, 1, W/H, W*1.4); gl.uniform4f(u('aurea.comp'), W, H, 1/W, 1/H); }
    let unit = 0;
    const bind = (name, t) => { const l = u(name); if (l===null) return; gl.activeTexture(gl.TEXTURE0+unit); gl.bindTexture(gl.TEXTURE_2D,t); gl.uniform1i(l,unit); unit++; };
    bind('aurea_source', srcTex);
    for (const n of inputs) bind(n, ps.inputs[n]==='source' ? srcTex : targets[ps.inputs[n]]);
    for (const n of hd.layerImgs) bind(n, srcTex);
    bind('aurea_history', srcTex);
    const t = tex(pw, ph, null);
    const fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
    gl.viewport(0,0,pw,ph); gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
    if (ps.target) targets[ps.target] = t; else outTex = t;
  });
  // display: linear premultiplied -> sRGB over a checkerboard
  const DFS = `#version 300 es
precision highp float; in vec2 v_uv; out vec4 o; uniform sampler2D s; uniform vec2 sz;
void main(){ vec4 c = texture(s, v_uv); vec2 q = floor(v_uv*sz/10.0); float ck = mod(q.x+q.y,2.0)<1.0?0.18:0.28;
 vec3 lin = c.rgb + vec3(ck*ck)*(1.0-clamp(c.a,0.0,1.0)); vec3 sr = mix(lin*12.92, 1.055*pow(max(lin,0.0),vec3(1.0/2.4))-0.055, step(0.0031308, lin));
 o = vec4(sr, 1.0); }`;
  const dp = gl.createProgram();
  gl.attachShader(dp, compile(gl, gl.VERTEX_SHADER, VS.replace('v_uv = p*0.5+0.5;','v_uv = p*0.5+0.5; v_uv.y = 1.0 - v_uv.y;')));
  gl.attachShader(dp, compile(gl, gl.FRAGMENT_SHADER, DFS)); gl.linkProgram(dp); gl.useProgram(dp);
  const l2 = gl.getAttribLocation(dp,'p'); gl.enableVertexAttribArray(l2); gl.vertexAttribPointer(l2,2,gl.FLOAT,false,0,0);
  gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0,0,RW,RH);
  gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, outTex); gl.uniform1i(gl.getUniformLocation(dp,'s'),0);
  gl.uniform2f(gl.getUniformLocation(dp,'sz'), RW, RH);
  gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
  shown.getContext('2d').drawImage(cv, 0, 0);
  const lose = gl.getExtension('WEBGL_lose_context'); if (lose) lose.loseContext();
  return box;
}
for (const pl of PLUGINS){
  try { renderPlugin(pl); }
  catch(e){ errors.push(pl.manifest.id+': '+e.message); const d=document.createElement('div'); d.className='e'; d.textContent=pl.manifest.name.en+'\n'+e.message.slice(0,600); document.body.appendChild(d); }
}
window.__done = true; window.__errors = errors;
</script></body></html>"""

RUNNER = r"""
const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const page = await browser.newPage({ viewport: { width: 1500, height: 900 }, deviceScaleFactor: 1 });
  page.on('console', m => console.log('console:', m.text()));
  await page.goto('file://' + process.argv[2]);
  await page.waitForFunction(() => window.__done === true, null, { timeout: 600000 });
  const errs = await page.evaluate(() => window.__errors);
  for (const e of errs) console.log('ERROR', e);
  await page.screenshot({ path: process.argv[3], fullPage: true });
  await browser.close();
})();
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    ap.add_argument("--time", type=float, default=1.0)
    ap.add_argument("--suite", default="cycore")
    ap.add_argument("--out")
    args = ap.parse_args()
    if not args.out:
        args.out = str(ROOT / args.suite / "preview.png")
    src = ROOT / args.suite / "src"
    plugins = []
    wanted = set(args.only.split(",")) if args.only else None
    for folder in sorted(src.iterdir()):
        if wanted and folder.name not in wanted:
            continue
        m = json.loads((folder / "plugin.json").read_text(encoding="utf-8"))
        sources = {p["shader"]: (folder / p["shader"]).read_text(encoding="utf-8") for p in m["passes"]}
        plugins.append({"manifest": m, "sources": sources})
    work = Path(args.out).with_suffix("")
    html = work.with_name(work.name + "_page.html")
    html.write_text(PAGE.replace("__PLUGINS__", json.dumps(plugins)).replace("__TIME__", str(args.time)),
                    encoding="utf-8")
    runner = work.with_name(work.name + "_run.js")
    runner.write_text(RUNNER, encoding="utf-8")
    r = subprocess.run(["node", str(runner), str(html), args.out], capture_output=True, text=True, timeout=900,
                       env={**__import__("os").environ, "NODE_PATH": subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()})
    print(r.stdout[-6000:])
    print(r.stderr[-3000:])
    html.unlink(missing_ok=True)
    runner.unlink(missing_ok=True)
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
