// True Color Grade - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion contributors. Licence: Apache-2.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return sk_layer(p); }
vec2 size;
float time;
float exposure;
float contrast;
float saturation;
float temperature;
float tint;
float lift;
float liftR;
float liftG;
float liftB;
float gamma;
float gammaR;
float gammaG;
float gammaB;
float gain;
float gainR;
float gainG;
float gainB;
float curveY1;
float curveY2;
float curveY3;
float curveR1;
float curveR2;
float curveR3;
float curveG1;
float curveG2;
float curveG3;
float curveB1;
float curveB2;
float curveB3;
float vibrance;
float shadows;
float highlights;
float blackPoint;
float whitePoint;
float gradeMix;
float hslRedH;
float hslRedS;
float hslRedL;
float hslYellowH;
float hslYellowS;
float hslYellowL;
float hslGreenH;
float hslGreenS;
float hslGreenL;
float hslCyanH;
float hslCyanS;
float hslCyanL;
float hslBlueH;
float hslBlueS;
float hslBlueL;
float hslMagentaH;
float hslMagentaS;
float hslMagentaL;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }

























































float cv(float x,float a,float b,float c){
 x=clamp(x,0.0,1.0)*4.0;
 if(x<1.0)return mix(0.0,a,x);
 if(x<2.0)return mix(a,b,x-1.0);
 if(x<3.0)return mix(b,c,x-2.0);
 return mix(c,1.0,x-3.0);
}


vec3 rgbHsl98(vec3 c){
 float high=max(c.r,max(c.g,c.b)),low=min(c.r,min(c.g,c.b)),d=high-low;
 float l=(high+low)*0.5,h=0.0,s=0.0;
 if(d>0.00001){s=d/max(0.00001,1.0-abs(2.0*l-1.0));
  if(high==c.r)h=mod((c.g-c.b)/d,6.0);else if(high==c.g)h=(c.b-c.r)/d+2.0;else h=(c.r-c.g)/d+4.0;
  h=fract(h/6.0+1.0);
 }
 return vec3(h,s,l);
}
vec3 hslRgb98(vec3 hsl){
 vec3 hue=clamp(abs(mod(hsl.x*6.0+vec3(0.0,4.0,2.0),6.0)-3.0)-1.0,0.0,1.0);
 return hsl.z+(hue-0.5)*(1.0-abs(2.0*hsl.z-1.0))*hsl.y;
}
float hueBand98(float hue,float center){float d=abs(hue-center);d=min(d,1.0-d);return 1.0-sk_smoothstep(0.0,1.0/6.0,d);}

vec4 sk_main(vec2 coord){
 vec4 src=vec4(sk_image(coord));
 vec3 rgb=src.a>0.00001?src.rgb/src.a:vec3(0.0);
 rgb*=exp2(exposure);
 rgb*=exp2(vec3(temperature*0.35-tint*0.12,tint*0.24,-temperature*0.35-tint*0.12));
 vec3 lo=vec3(lift*0.25)+vec3(liftR,liftG,liftB)*0.25;
 vec3 ga=exp2(vec3(gamma)+vec3(gammaR,gammaG,gammaB));
 vec3 hi=exp2(vec3(gain)+vec3(gainR,gainG,gainB));
 rgb=max(vec3(0.0),rgb+(vec3(1.0)-rgb)*lo);
 rgb=sk_pow(rgb,vec3(1.0)/ga)*hi;
 rgb=(rgb-vec3(0.5))*contrast+vec3(0.5);
 float lum=dot(rgb,vec3(0.2126,0.7152,0.0722));
 rgb=mix(vec3(lum),rgb,saturation);
 rgb=vec3(cv(rgb.r,curveY1,curveY2,curveY3),cv(rgb.g,curveY1,curveY2,curveY3),cv(rgb.b,curveY1,curveY2,curveY3));
 rgb=vec3(cv(rgb.r,curveR1,curveR2,curveR3),cv(rgb.g,curveG1,curveG2,curveG3),cv(rgb.b,curveB1,curveB2,curveB3));

 if(abs(shadows)+abs(highlights)+abs(blackPoint)+abs(whitePoint-1.0)>0.000001){
  float toneLum=clamp(dot(rgb,vec3(0.2126,0.7152,0.0722)),0.0,1.0);
  float shadowMask=1.0-sk_smoothstep(0.12,0.62,toneLum),highlightMask=sk_smoothstep(0.38,0.9,toneLum);
  rgb*=exp2((shadows*shadowMask+highlights*highlightMask)*1.5);
  rgb=(rgb-vec3(blackPoint))/max(0.01,whitePoint-blackPoint);
 }
 if(abs(hslRedH) + abs(hslRedS) + abs(hslRedL) + abs(hslYellowH) + abs(hslYellowS) + abs(hslYellowL) + abs(hslGreenH) + abs(hslGreenS) + abs(hslGreenL) + abs(hslCyanH) + abs(hslCyanS) + abs(hslCyanL) + abs(hslBlueH) + abs(hslBlueS) + abs(hslBlueL) + abs(hslMagentaH) + abs(hslMagentaS) + abs(hslMagentaL)>0.000001){
  vec3 hsl=rgbHsl98(clamp(rgb,0.0,1.0)),delta=vec3(0.0);
  float chroma=sk_smoothstep(0.01,0.08,hsl.y);
  delta+=hueBand98(hsl.x,0.0/6.0)*vec3(hslRedH,hslRedS,hslRedL);
  delta+=hueBand98(hsl.x,1.0/6.0)*vec3(hslYellowH,hslYellowS,hslYellowL);
  delta+=hueBand98(hsl.x,2.0/6.0)*vec3(hslGreenH,hslGreenS,hslGreenL);
  delta+=hueBand98(hsl.x,3.0/6.0)*vec3(hslCyanH,hslCyanS,hslCyanL);
  delta+=hueBand98(hsl.x,4.0/6.0)*vec3(hslBlueH,hslBlueS,hslBlueL);
  delta+=hueBand98(hsl.x,5.0/6.0)*vec3(hslMagentaH,hslMagentaS,hslMagentaL);
  hsl.x=fract(hsl.x+delta.x*chroma/360.0+1.0);
  hsl.y=clamp(hsl.y*(1.0+delta.y*chroma),0.0,1.0);
  hsl.z=clamp(hsl.z+delta.z*chroma,0.0,1.0);
  rgb=hslRgb98(hsl);
 }
 if(abs(vibrance)>0.000001){
  float high=max(rgb.r,max(rgb.g,rgb.b)),low=min(rgb.r,min(rgb.g,rgb.b));
  float sat=high>0.00001?(high-low)/high:0.0;
  float factor=1.0+vibrance*(vibrance>0.0?1.0-sat:1.0);
  float y=dot(rgb,vec3(0.2126,0.7152,0.0722));rgb=mix(vec3(y),rgb,factor);
 }
 return vec4(mix(src.rgb,clamp(rgb,0.0,1.0)*src.a,gradeMix),src.a);

}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    exposure = p_exposure;
    contrast = p_contrast;
    saturation = p_saturation;
    temperature = p_temperature;
    tint = p_tint;
    lift = p_lift;
    liftR = p_liftR;
    liftG = p_liftG;
    liftB = p_liftB;
    gamma = p_gamma;
    gammaR = p_gammaR;
    gammaG = p_gammaG;
    gammaB = p_gammaB;
    gain = p_gain;
    gainR = p_gainR;
    gainG = p_gainG;
    gainB = p_gainB;
    curveY1 = p_curveY1;
    curveY2 = p_curveY2;
    curveY3 = p_curveY3;
    curveR1 = p_curveR1;
    curveR2 = p_curveR2;
    curveR3 = p_curveR3;
    curveG1 = p_curveG1;
    curveG2 = p_curveG2;
    curveG3 = p_curveG3;
    curveB1 = p_curveB1;
    curveB2 = p_curveB2;
    curveB3 = p_curveB3;
    vibrance = p_vibrance;
    shadows = p_shadows;
    highlights = p_highlights;
    blackPoint = p_blackPoint;
    whitePoint = p_whitePoint;
    gradeMix = p_gradeMix;
    hslRedH = p_hslRedH;
    hslRedS = p_hslRedS;
    hslRedL = p_hslRedL;
    hslYellowH = p_hslYellowH;
    hslYellowS = p_hslYellowS;
    hslYellowL = p_hslYellowL;
    hslGreenH = p_hslGreenH;
    hslGreenS = p_hslGreenS;
    hslGreenL = p_hslGreenL;
    hslCyanH = p_hslCyanH;
    hslCyanS = p_hslCyanS;
    hslCyanL = p_hslCyanL;
    hslBlueH = p_hslBlueH;
    hslBlueS = p_hslBlueS;
    hslBlueL = p_hslBlueL;
    hslMagentaH = p_hslMagentaH;
    hslMagentaS = p_hslMagentaS;
    hslMagentaL = p_hslMagentaL;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
