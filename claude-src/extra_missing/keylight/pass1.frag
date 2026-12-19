// ---- aurea-plugins shared helpers (prepended to every pass) ----
// Colour: linear RGB, premultiplied alpha in/out; fx_straight/fx_out convert.
vec2 fx_px(vec2 q_uv) { return q_uv * aurea.region.zw; }
vec2 fx_uv(vec2 q_px) { return q_px / max(aurea.region.zw, vec2(1.0)); }
vec4 fx_src(vec2 q_uv) { return textureLod(aurea_source, q_uv, 0.0); }
vec4 fx_straight(vec4 q_c) { return aurea_unpremultiply(q_c); }
vec4 fx_out(vec4 q_c) { return aurea_premultiply(vec4(max(q_c.rgb, vec3(0.0)), clamp(q_c.a, 0.0, 1.0))); }
float fx_luma(vec3 q_c) { return aurea_luma(max(q_c, vec3(0.0))); }
vec3 fx_srgb(vec3 q_c) { return aurea_linear_to_srgb(max(q_c, vec3(0.0))); }
vec3 fx_lin(vec3 q_c) { return aurea_srgb_to_linear(max(q_c, vec3(0.0))); }
float fx_hash(vec2 q_p) { return aurea_hash(q_p); }
float fx_hash1(float q_p) { return aurea_hash(vec2(q_p, q_p * 1.37 + 11.1)); }
vec2 fx_hash2(vec2 q_p) { return aurea_hash2(q_p); }
float fx_noise(vec2 q_p) { return aurea_noise(q_p); }
float fx_fbm(vec2 q_p, int q_oct) { return aurea_fbm(q_p, q_oct); }
vec2 fx_rot(vec2 q_v, float q_a) { float q_c = cos(q_a); float q_s = sin(q_a); return vec2(q_c * q_v.x - q_s * q_v.y, q_s * q_v.x + q_c * q_v.y); }
// AE direction convention: 0 = up, clockwise, y down.
vec2 fx_dir(float q_a) { return vec2(sin(q_a), -cos(q_a)); }
float fx_inlayer(vec2 q_uv) {
    vec2 q_l = aurea_layer_uv(q_uv);
    return step(0.0, q_l.x) * step(q_l.x, 1.0) * step(0.0, q_l.y) * step(q_l.y, 1.0);
}
vec3 fx_rgb2hsv(vec3 q_c) {
    vec4 q_K = vec4(0.0, -1.0 / 3.0, 2.0 / 3.0, -1.0);
    vec4 q_p = mix(vec4(q_c.bg, q_K.wz), vec4(q_c.gb, q_K.xy), step(q_c.b, q_c.g));
    vec4 q_q = mix(vec4(q_p.xyw, q_c.r), vec4(q_c.r, q_p.yzx), step(q_p.x, q_c.r));
    float q_d = q_q.x - min(q_q.w, q_q.y);
    return vec3(abs(q_q.z + (q_q.w - q_q.y) / (6.0 * q_d + 1e-6)), q_d / (q_q.x + 1e-6), q_q.x);
}
vec3 fx_hsv2rgb(vec3 q_c) {
    vec3 q_p = abs(fract(q_c.xxx + vec3(1.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0);
    return q_c.z * mix(vec3(1.0), clamp(q_p - 1.0, 0.0, 1.0), q_c.y);
}
// Blend modes on straight-alpha linear colours. 0 Normal 1 Add 2 Multiply
// 3 Screen 4 Overlay 5 Soft Light 6 Hard Light 7 Darken 8 Lighten
// 9 Difference 10 Exclusion 11 Subtract
vec3 fx_blend(vec3 q_base, vec3 q_top, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_base + q_top;
    if (q_m == 2) return q_base * q_top;
    if (q_m == 3) return q_base + q_top - q_base * q_top;
    if (q_m == 4) return mix(2.0 * q_base * q_top, 1.0 - 2.0 * (1.0 - q_base) * (1.0 - q_top), step(0.5, q_base));
    if (q_m == 5) return mix(q_base - (1.0 - 2.0 * q_top) * q_base * (1.0 - q_base),
                             q_base + (2.0 * q_top - 1.0) * (sqrt(max(q_base, 0.0)) - q_base), step(0.5, q_top));
    if (q_m == 6) return mix(2.0 * q_base * q_top, 1.0 - 2.0 * (1.0 - q_base) * (1.0 - q_top), step(0.5, q_top));
    if (q_m == 7) return min(q_base, q_top);
    if (q_m == 8) return max(q_base, q_top);
    if (q_m == 9) return abs(q_base - q_top);
    if (q_m == 10) return q_base + q_top - 2.0 * q_base * q_top;
    if (q_m == 11) return max(q_base - q_top, 0.0);
    return q_top;
}
vec4 fx_composite(vec4 q_top, vec4 q_bot, float q_mode) {
    vec4 q_t = fx_straight(q_top); vec4 q_b = fx_straight(q_bot);
    vec3 q_mixed = mix(q_t.rgb, fx_blend(q_b.rgb, q_t.rgb, q_mode), q_b.a);
    float q_al = q_t.a + q_b.a * (1.0 - q_t.a);
    return vec4(q_mixed * q_t.a + q_b.rgb * q_b.a * (1.0 - q_t.a), q_al);
}
// Golden-angle disc blur of the source, radius in layer px. q_taps <= 64.
vec4 fx_blur_src(vec2 q_uv, float q_radius_px, int q_taps) {
    if (q_radius_px < 0.5) return fx_src(q_uv);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_r = q_radius_px * sqrt(q_t);
        float q_w = exp(-2.2 * q_t);
        q_sum += fx_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_r)) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
// Same disc blur for an arbitrary sampler (previous pass).
vec4 fx_blur_tex(sampler2D q_s, vec2 q_uv, float q_radius_px, int q_taps) {
    if (q_radius_px < 0.5) return textureLod(q_s, q_uv, 0.0);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_r = q_radius_px * sqrt(q_t);
        float q_w = exp(-2.2 * q_t);
        q_sum += textureLod(q_s, q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_r), 0.0) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
// Soft thresholded highlights (premultiplied), for glow/flare passes.
vec4 fx_bright(vec4 q_c, float q_thresh, float q_soft) {
    float q_l = fx_luma(q_c.rgb);
    float q_k = smoothstep(q_thresh, q_thresh + max(q_soft, 0.001), q_l);
    return q_c * q_k;
}
float fx_voronoi(vec2 q_p, out vec2 q_id, out float q_edge) {
    vec2 q_i = floor(q_p); vec2 q_f = fract(q_p);
    float q_f1 = 8.0; float q_f2 = 8.0; vec2 q_best = vec2(0.0);
    for (int q_y = -1; q_y <= 1; ++q_y) {
        for (int q_x = -1; q_x <= 1; ++q_x) {
            vec2 q_g = vec2(float(q_x), float(q_y));
            vec2 q_o = fx_hash2(q_i + q_g);
            vec2 q_r = q_g + q_o - q_f;
            float q_d = dot(q_r, q_r);
            if (q_d < q_f1) { q_f2 = q_f1; q_f1 = q_d; q_best = q_i + q_g; }
            else if (q_d < q_f2) { q_f2 = q_d; }
        }
    }
    q_id = q_best;
    q_edge = sqrt(q_f2) - sqrt(q_f1);
    return sqrt(q_f1);
}


vec4 emS(vec2 q){ return fx_straight(fx_src(q)); }
float emChan(vec4 q_c,float q_m){ int q_i=int(floor(q_m+0.5));
 if(q_i==1) return q_c.r; if(q_i==2) return q_c.g; if(q_i==3) return q_c.b;
 if(q_i==4) return q_c.a; if(q_i==5) return max(q_c.r,max(q_c.g,q_c.b));
 if(q_i==6) return min(q_c.r,min(q_c.g,q_c.b)); return fx_luma(q_c.rgb); }
vec4 emBlur(vec2 q,float q_r){ return fx_straight(fx_blur_src(q,max(q_r,0.0),32)); }
vec3 emSat(vec3 q_c,float q_a){ float q_l=fx_luma(q_c); return max(mix(vec3(q_l),q_c,q_a),vec3(0.0)); }
vec3 emHSV(vec3 q_c,float q_h,float q_s,float q_v){ vec3 q_x=fx_rgb2hsv(max(q_c,vec3(0.0)));
 q_x.x=fract(q_x.x+q_h/360.0); q_x.y=clamp(q_x.y*q_s,0.0,1.0); q_x.z=max(q_x.z*q_v,0.0); return fx_hsv2rgb(q_x); }
vec3 emTemp(vec3 q_c,float q_t,float q_ti){ return max(q_c*vec3(1.0+q_t*0.003,1.0+q_ti*0.002,1.0-q_t*0.003),vec3(0.0)); }
vec3 emContrast(vec3 q_c,float q_b,float q_k,float q_g){ vec3 q_x=max(q_c*q_b,vec3(0.0));
 q_x=(q_x-0.18)*q_k+0.18; return pow(max(q_x,vec3(0.0)),vec3(1.0/max(q_g,0.05))); }
float emEdge(vec2 q,float q_r){ vec2 q_e=fx_uv(vec2(max(q_r,0.5)));
 float q_dx=fx_luma(emS(q+vec2(q_e.x,0.0)).rgb)-fx_luma(emS(q-vec2(q_e.x,0.0)).rgb);
 float q_dy=fx_luma(emS(q+vec2(0.0,q_e.y)).rgb)-fx_luma(emS(q-vec2(0.0,q_e.y)).rgb);
 return clamp(length(vec2(q_dx,q_dy))*2.5+abs(fx_luma(emS(q).rgb)-fx_luma(emBlur(q,q_r*2.0).rgb))*2.0,0.0,1.0); }
vec4 emDirBlur(vec2 q,vec2 q_dir,float q_len){ if(q_len<0.5) return emS(q);
 vec4 q_s=vec4(0.0); float q_w=0.0;
 for(int q_i=0;q_i<25;q_i++){ float q_t=float(q_i)/24.0-0.5; float q_ww=exp(-4.0*q_t*q_t);
  q_s+=emS(q+fx_uv(q_dir*q_len*q_t))*q_ww; q_w+=q_ww; } return q_s/max(q_w,1e-5); }
vec4 emRadial(vec2 q,vec2 q_c,float q_amt,float q_spin){ vec4 q_s=vec4(0.0); float q_w=0.0;
 for(int q_i=0;q_i<25;q_i++){ float q_t=float(q_i)/24.0; vec2 q_p=mix(q,q_c,q_amt*q_t);
  q_p=q_c+fx_rot(q_p-q_c,q_spin*q_t); float q_ww=1.0-q_t*0.6; q_s+=emS(q_p)*q_ww; q_w+=q_ww; }
 return q_s/max(q_w,1e-5); }
float emFbm(vec2 q_p,float q_det){ return fx_fbm(q_p,int(clamp(q_det,1.0,6.0))); }
vec3 emCurve3(vec3 q_c,float q_sh,float q_hi,float q_mid){ vec3 q_x=clamp(q_c,0.0,2.0);
 q_x+=q_sh*0.01*pow(clamp(1.0-q_x,0.0,1.0),vec3(2.0));
 q_x+=q_hi*0.005*pow(clamp(q_x,0.0,1.0),vec3(2.0));
 q_x*=1.0+q_mid*0.004*sin(clamp(fx_luma(q_x),0.0,1.0)*3.14159); return max(q_x,vec3(0.0)); }
float emMatteVal(vec4 q_c,float q_m){ vec4 q_s=fx_straight(q_c); int q_i=int(floor(q_m+0.5));
 if(q_i==1) return q_s.r; if(q_i==2) return q_s.g; if(q_i==3) return q_s.b;
 if(q_i==4) return q_s.a; return fx_luma(q_s.rgb); }

vec4 em_post(vec4 q_fx, vec2 q_uv, vec4 q_src){
 vec3 q_c=max(q_fx.rgb,vec3(0.0)); float q_a=clamp(q_fx.a,0.0,1.0);
 float q_amt=clamp(emAmount/100.0,0.0,2.0);
 q_amt*=1.0+emAnimAmt/100.0*0.5*sin(aurea.time.x*emAnimSpeed*6.2831853+emAnimPhase*0.0174533);
 if(emUseMask>0.5){ vec2 q_d=(q_uv-emCenter)*vec2(aurea.region.z/max(aurea.region.w,1.0),1.0);
  float q_r=emRadius/100.0; float q_dist=length(q_d)*1.4142;
  int q_sh=int(floor(emMaskShape+0.5));
  if(q_sh==1) q_dist=length(q_d*vec2(0.65,1.3))*1.4142;
  if(q_sh==2) q_dist=max(abs(q_d.x),abs(q_d.y))*2.0;
  if(q_sh==3) q_dist=abs(q_uv.y-emCenter.y)*2.0;
  if(q_sh==4) q_dist=abs(q_uv.x-emCenter.x)*2.0;
  float q_m=1.0-smoothstep(q_r*(1.0-emFeather/200.0),q_r*(1.0+emFeather/200.0)+0.001,q_dist);
  if(emMaskInvert>0.5) q_m=1.0-q_m; q_amt*=q_m; }
 float q_l0=fx_luma(q_src.rgb);
 q_amt*=1.0-emProtectShadow/100.0*pow(clamp(1.0-q_l0,0.0,1.0),2.0);
 q_amt*=1.0-emProtectHigh/100.0*pow(clamp(q_l0,0.0,1.0),2.0);
 q_c=mix(q_c,vec3(1.0)-clamp(q_c,0.0,1.0),emInvertAmt/100.0);
 int q_ch=int(floor(emChannel+0.5));
 if(q_ch>=1&&q_ch<=3){ vec3 q_o=q_src.rgb;
  if(q_ch==1) q_o.r=q_c.r; if(q_ch==2) q_o.g=q_c.g; if(q_ch==3) q_o.b=q_c.b; q_c=q_o; }
 if(q_ch==4){ float q_dl=fx_luma(q_c)-q_l0; q_c=max(q_src.rgb+vec3(q_dl),vec3(0.0)); }
 if(q_ch==5) q_c=q_src.rgb;
 float q_ak=q_ch==5?1.0:q_amt;
 q_c=mix(q_src.rgb,q_c,clamp(q_amt,0.0,1.0));
 if(q_amt>1.0) q_c=max(q_c+(q_c-q_src.rgb)*(q_amt-1.0),vec3(0.0));
 q_a=mix(q_src.a,q_a,clamp(q_ak,0.0,1.0));
 if(emSatPreserve>0.01){ float q_s0=max(q_src.rgb.r,max(q_src.rgb.g,q_src.rgb.b))-min(q_src.rgb.r,min(q_src.rgb.g,q_src.rgb.b));
  float q_s1=max(q_c.r,max(q_c.g,q_c.b))-min(q_c.r,min(q_c.g,q_c.b));
  q_c=emSat(q_c,mix(1.0,clamp(q_s0/max(q_s1,1e-4),0.0,3.0),emSatPreserve/100.0)); }
 if(emLumaPreserve>0.01){ q_c*=mix(1.0,clamp(q_l0/max(fx_luma(q_c),1e-4),0.0,3.0),emLumaPreserve/100.0); }
 q_c=clamp((q_c-finBlackPoint)/max(finWhitePoint-finBlackPoint,0.05),0.0,2.0);
 q_c=q_c*vec3(finGainR,finGainG,finGainB)+vec3(finLiftR,finLiftG,finLiftB);
 q_c=pow(max(q_c,vec3(0.0)),vec3(1.0/max(finGammaR,0.05),1.0/max(finGammaG,0.05),1.0/max(finGammaB,0.05)));
 float q_mx=max(q_c.r,max(q_c.g,q_c.b)); float q_mn=min(q_c.r,min(q_c.g,q_c.b));
 q_c=emSat(q_c,1.0+finVibrance/100.0*(1.0-clamp(q_mx-q_mn,0.0,1.0)));
 float q_ll=fx_luma(q_c);
 q_c=mix(q_c,finShadowTint.rgb,finShadowAmt/100.0*pow(clamp(1.0-q_ll,0.0,1.0),2.0));
 q_c=mix(q_c,finHighTint.rgb,finHighAmt/100.0*pow(clamp(q_ll,0.0,1.0),2.0));
 q_c=max((q_c-0.18)*finMidContrast+0.18,vec3(0.0));
 if(finSoftClip>0.01) q_c=mix(q_c,q_c/(1.0+max(q_c-vec3(0.7),vec3(0.0))),finSoftClip/100.0);
 if(finSharpen>0.01||abs(finClarity)>0.01||abs(finTexture)>0.01){
  vec3 q_bl=emBlur(q_uv,finSharpenRadius).rgb; vec3 q_bl2=emBlur(q_uv,finSharpenRadius*4.0).rgb;
  q_c=max(q_c+(q_c-q_bl)*finSharpen/100.0+(q_c-q_bl2)*finClarity/200.0+(q_bl-q_bl2)*finTexture/100.0,vec3(0.0)); }
 float q_edge=emEdge(q_uv,2.0);
 q_c*=1.0-finEdgeDarken/100.0*q_edge*0.7; q_c+=finEdgeLighten/100.0*q_edge*0.35;
 if(finGlowAmt>0.01){ vec4 q_g=emBlur(q_uv,finGlowRadius);
  float q_k=smoothstep(finGlowThr,finGlowThr+0.25,fx_luma(q_g.rgb));
  q_c+=q_g.rgb*finGlowTint.rgb*q_k*finGlowAmt/100.0; }
 if(finHalation>0.01){ vec4 q_h=emBlur(q_uv,finGlowRadius*0.6);
  q_c+=vec3(q_h.r*0.9,q_h.g*0.35,q_h.b*0.15)*finHalation/100.0*smoothstep(0.45,0.9,fx_luma(q_h.rgb)); }
 if(finChromaFringe>0.01){ vec2 q_o=fx_uv(vec2(finChromaFringe,0.0));
  q_c.r=mix(q_c.r,emS(q_uv+q_o).r,0.5); q_c.b=mix(q_c.b,emS(q_uv-q_o).b,0.5); }
 if(finGrainAmt>0.01){ vec2 q_gp=floor(fx_px(q_uv)/max(finGrainSize,0.1)); float q_t=floor(aurea.time.y);
  float q_g=fx_hash(q_gp+q_t*0.37+float(finSeed)*13.7+float(emSeed))-0.5;
  vec3 q_gc=vec3(fx_hash(q_gp+91.7+q_t*0.37),fx_hash(q_gp+47.3+q_t*0.37),fx_hash(q_gp+23.9+q_t*0.37))-0.5;
  q_c=max(q_c+mix(vec3(q_g),q_gc,finGrainColor/100.0)*finGrainAmt/100.0*0.35,vec3(0.0)); }
 if(finFlicker>0.01){ float q_f=fx_hash(vec2(floor(aurea.time.x*finFlickerSpeed),float(finSeed)));
  q_c*=1.0+(q_f-0.5)*2.0*finFlicker/100.0; }
 if(finPulse>0.01) q_c*=1.0+sin(aurea.time.x*finPulseSpeed*6.2831853+finPulsePhase*0.0174533)*finPulse/200.0;
 if(finVigAmt>0.01){ vec2 q_d=(q_uv-0.5)*vec2(aurea.region.z/max(aurea.region.w,1.0),1.0);
  float q_v=smoothstep(finVigRadius,finVigRadius-max(finVigSoft,0.01),length(q_d)*1.4142);
  q_c*=mix(1.0,q_v,finVigAmt/100.0); }
 q_a=pow(clamp(q_a*finAlphaGain,0.0,1.0),1.0/max(finAlphaGamma,0.05));
 if(abs(finAlphaChoke)>0.01){ vec2 q_e=fx_uv(vec2(abs(finAlphaChoke)));
  float q_na=0.25*(fx_src(q_uv+vec2(q_e.x,0.0)).a+fx_src(q_uv-vec2(q_e.x,0.0)).a+fx_src(q_uv+vec2(0.0,q_e.y)).a+fx_src(q_uv-vec2(0.0,q_e.y)).a);
  float q_tg=finAlphaChoke>0.0?min(q_a,q_na):max(q_a,q_na);
  q_a=clamp(mix(q_a,q_tg,clamp(abs(finAlphaChoke)/32.0,0.0,1.0)),0.0,1.0); }
 if(finPremultFix>0.01) q_c=mix(q_c,q_c*max(q_a,0.001),finPremultFix/100.0);
 if(emEdgeSoft>0.01){ vec2 q_luv=aurea_layer_uv(q_uv); vec2 q_ep=fx_uv(vec2(emEdgeSoft));
  q_a*=smoothstep(0.0,q_ep.x,q_luv.x)*smoothstep(1.0,1.0-q_ep.x,q_luv.x)*smoothstep(0.0,q_ep.y,q_luv.y)*smoothstep(1.0,1.0-q_ep.y,q_luv.y); }
 float q_mixk=finMix/100.0;
 if(finMatteLayer_connected){ float q_mv=emMatteVal(textureLod(finMatteLayer,q_uv,0.0),finMatteUse);
  if(finMatteInvert>0.5) q_mv=1.0-q_mv;
  if(finMatteFeather>0.01||abs(finMatteChoke)>0.01){
   vec2 q_e=fx_uv(vec2(max(max(finMatteFeather,abs(finMatteChoke))*0.25,0.5)));
   float q_avg=0.25*(emMatteVal(textureLod(finMatteLayer,q_uv+vec2(q_e.x,0.0),0.0),finMatteUse)
    +emMatteVal(textureLod(finMatteLayer,q_uv-vec2(q_e.x,0.0),0.0),finMatteUse)
    +emMatteVal(textureLod(finMatteLayer,q_uv+vec2(0.0,q_e.y),0.0),finMatteUse)
    +emMatteVal(textureLod(finMatteLayer,q_uv-vec2(0.0,q_e.y),0.0),finMatteUse));
   q_mv=clamp(mix(q_mv,q_avg,clamp(finMatteFeather/100.0,0.0,1.0))+finMatteChoke/100.0,0.0,1.0); }
  int q_cm=int(floor(finCombine+0.5));
  float q_gate=q_cm==0?clamp(q_mv*1.5,0.0,1.0):q_cm==1?q_mv*q_mv:q_cm==2?q_mv:abs(q_mv-0.5)*2.0;
  q_mixk*=clamp(q_gate,0.0,1.0)*clamp(finMatteOpacity,0.0,1.0); }
 vec3 q_blended=fx_blend(max(q_src.rgb,vec3(0.0)),max(q_c,vec3(0.0)),finBlendMode);
 vec3 q_rgb=mix(max(q_src.rgb,vec3(0.0)),q_blended,clamp(q_mixk,0.0,1.0));
 float q_out_a=mix(q_src.a,q_a,clamp(q_mixk,0.0,1.0))*finOpacity/100.0;
 int q_vm=int(floor(finViewMode+0.5));
 if(q_vm==1) return fx_out(q_src);
 if(q_vm==2) return fx_out(vec4(vec3(q_out_a),1.0));
 if(q_vm==3) return fx_out(vec4(abs(q_rgb-q_src.rgb)*3.0,1.0));
 return fx_out(vec4(q_rgb,q_out_a));
}

vec4 aurea_main(vec2 uv){
 vec4 src=emS(uv);
 vec3 rgb=src.rgb; float alpha=src.a;
 vec2 px=fx_px(uv);
 vec4 fx=src;
vec4 work=klScreenPreBlur>0.01?mix(src,emBlur(uv,klScreenPreBlur),0.55):src;
 vec3 sc=klScreenColor.rgb;
 if(klLockAnalysed>0.5) sc=mix(sc,keyColor.rgb,0.5);
 float dominant=max(sc.r,max(sc.g,sc.b));
 vec3 bal=vec3(klScreenBalance/50.0,1.0,2.0-klScreenBalance/50.0);
 float keyDist=length((work.rgb-sc)*bal)*klScreenGain/100.0;
 float matte=smoothstep(0.08,0.62,keyDist);
 matte=clamp((matte-klClipBlack/100.0)/max(klClipWhite/100.0-klClipBlack/100.0,0.05),0.0,1.0);
 matte=mix(matte,emBlur(uv,klScreenSoftness).a*0.4+matte*0.6,clamp(klScreenSoftness/36.0,0.0,0.55));
 matte=clamp(matte+(klAlphaBias-50.0)/220.0,0.0,1.0);
 matte=mix(matte,1.0,klInsideMask/100.0*smoothstep(0.6,0.95,matte));
 matte=mix(matte,0.0,klOutsideMask/100.0*smoothstep(0.4,0.05,matte));
 fx.a=matte*max(alpha,0.9);
 float spill=1.0-matte;
 vec3 despilled=rgb; despilled.g=mix(rgb.g,(rgb.r+rgb.b)*0.5,spill*klDespillBias/100.0);
 if(sc.r>dominant-0.01) despilled.r=mix(rgb.r,(rgb.g+rgb.b)*0.5,spill*klDespillBias/100.0);
 if(sc.b>dominant-0.01) despilled.b=mix(rgb.b,(rgb.r+rgb.g)*0.5,spill*klDespillBias/100.0);
 fx.rgb=despilled;
 int kv2=int(floor(klView+0.5));
 if(kv2==1||kv2==3) fx=vec4(vec3(fx.a),1.0);
 if(kv2==2) fx=vec4(fx.a>0.95?vec3(1.0):fx.a<0.05?vec3(0.0):vec3(0.6,0.6,0.6),1.0);
 if(kv2==4) fx.a=1.0;

{ fx.a=clamp((fx.a-keyCleanBlack/100.0)/max(keyCleanWhite/100.0-keyCleanBlack/100.0,0.01),0.0,1.0);
  fx.a=pow(clamp(fx.a,0.0,1.0),1.0/max(keyMatteGamma,0.05));
  fx.a=clamp((fx.a-0.5)*keyMatteContrast/100.0+0.5,0.0,1.0);
  if(abs(keyChoke)>0.01){ vec2 e=fx_uv(vec2(abs(keyChoke)*0.3));
   float na=0.25*(emS(uv+vec2(e.x,0.0)).a+emS(uv-vec2(e.x,0.0)).a+emS(uv+vec2(0.0,e.y)).a+emS(uv-vec2(0.0,e.y)).a);
   fx.a=clamp(mix(fx.a,keyChoke>0.0?min(fx.a,na):max(fx.a,na),clamp(abs(keyChoke)/50.0,0.0,1.0)),0.0,1.0); }
  if(keyFeather>0.01||keyEdgeBlur>0.01){
   float ba=emBlur(uv,max(keyFeather,keyEdgeBlur)).a;
   fx.a=mix(fx.a,ba,clamp((keyFeather+keyEdgeBlur)/60.0,0.0,0.7)); }
  float sim=1.0-clamp(length(rgb-keyColor.rgb)*1.4,0.0,1.0);
  float spillGate=smoothstep(1.0-keyTolerance/100.0-keySoftness/100.0,1.0-keyTolerance/200.0,sim);
  vec3 despilled=mix(fx.rgb,keySpillColor.rgb*(0.4+fx_luma(fx.rgb)),keyDespillSat/100.0);
  fx.rgb=mix(fx.rgb,despilled,spillGate*keySpill/100.0*(1.0-fx.a*0.5));
  int kv=int(floor(keyView+0.5));
  if(kv==1) fx=vec4(vec3(fx.a),1.0);
  if(kv==2) fx=vec4(vec3(emEdge(uv,2.0)),1.0);
  if(kv==3) fx=vec4(vec3(spillGate),1.0); }

 return em_post(fx,uv,src);
}
