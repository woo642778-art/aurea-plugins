// New ColorTemp - ported to AUREA GLSL from SkSL.
// Source: Toji Motion and Tanryu, collected by anxyis. Licence: GPL-3.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return sk_layer(p); }
vec4 screen;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
vec4 color1;
vec4 color2;
float intensity;
float alpha;
float bright;
int blendMode_ix;
float alphab;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











int blendMode_v = 0;
int _ac_blendMode(int k) { if (k == 0) return 0; if (k == 1) return 25; if (k == 2) return 1; if (k == 3) return 2; if (k == 4) return 3; if (k == 5) return 4; if (k == 6) return 11; if (k == 7) return 5; if (k == 8) return 8; if (k == 9) return 17; if (k == 10) return 14; if (k == 11) return 15; if (k == 12) return 13; if (k == 13) return 12; if (k == 14) return 6; if (k == 15) return 7; if (k == 16) return 9; if (k == 17) return 10; if (k == 18) return 16; if (k == 19) return 21; if (k == 20) return 22; if (k == 21) return 18; if (k == 22) return 19; if (k == 23) return 20; if (k == 24) return 23; return 24; }

vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 acLayerSize = vec2(0);
mat4 acLayerToScreen = mat4(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec2 _ac_layerToNorm(vec2 uv) { vec3 a = fromLayer * vec3(vec2(uv.x, 1.0 - uv.y) * layer, 1.0); return _ac_norm(a.xy / a.z - screen.xy); }
vec4 newLayer(vec4 a,vec4 b){
    return a*(1.0-b.a)+b;
}
mat2 rot2m(float a){
    float s=sin(a);
    float c=cos(a);
    return mat2(c,-s,s,c);
}
vec2 l2s(vec2 v){
    return (vec4(v,0.0,1.0)*acLayerToScreen).xy;
}
const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
vec3 hsv2rgb(vec3 c){
    vec4 K=vec4(1.0,2.0/3.0,1.0/3.0,3.0);
    vec3 p=abs(fract(c.xxx+K.xyz)*6.0-K.www);
    return c.z*mix(K.xxx,clamp(p-K.xxx,0.0,1.0),c.y);
}
vec3 rgb2hsv(vec3 c){
    vec4 K=vec4(0.0,-1.0/3.0,2.0/3.0,-1.0);
    vec4 p=mix(vec4(c.bg,K.wz),vec4(c.gb,K.xy),step(c.b,c.g));
    vec4 q=mix(vec4(p.xyw,c.r),vec4(c.r,p.yzx),step(p.x,c.r));
    float d=q.x-min(q.w,q.y);
    float e=1.0e-10;
    return vec3(abs(q.z+(q.w-q.y)/(6.0*d+e)),d/(q.x+e),q.x);
}
mat3 rgb2yuv=mat3(0.299,0.587,0.114,-0.14713,-0.28886,0.436,0.615,-0.51499,-0.10001);
mat3 yuv2rgb=mat3(1.0,0.0,1.13983,1.0,-0.39465,-0.58060,1.0,2.03211,0.0);
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec2 image_size=(acScreenSize);
    vec2 iResolution=vec2(acScreenSize.x,acScreenSize.y);
    vec2 iMouse=vec2(0.5,0.5);
    vec4 fragColor = vec4(0);
    vec4 dst = vec4(0);
    vec4 rgbaColor = vec4(0);
    vec4 yiqaColor = vec4(0);
    vec3 yiqaTempColor = vec3(0);
    vec4 rgbaTempColor = vec4(0);
    float factorx = 0.0;
    float negFactor = 0.0;
    float posFactor = 0.0;
    vec3 coolRGBColor=color1.rgb;
    vec3 warmRGBColor=color2.rgb;
    const mat4 YIQMatrix=mat4(0.299,0.596,0.212,0.000,0.587,-0.275,-0.523,0.000,0.114,-0.321,0.311,0.000,0.000,0.000,0.000,1.000);
    const mat4 inverseYIQ=mat4(1.0,1.0,1.0,0.0,0.956,-0.272,-1.10,0.0,0.621,-0.647,1.70,0.0,0.0,0.0,0.0,1.0);
    const vec3 YIQVy=vec3(0.596,-0.275,-0.321);
    const vec3 YIQVz=vec3(0.212,-0.523,0.311);
    negFactor=sign(max(-intensity,0.0));
    posFactor=step(0.0,intensity);
    rgbaColor=_ac_tex(acScreenNorm.st);
    yiqaColor=YIQMatrix*rgbaColor;
    yiqaTempColor=coolRGBColor*negFactor+warmRGBColor*posFactor;
    factorx=abs(intensity);
    yiqaColor.y=dot(YIQVy,yiqaTempColor);
    yiqaColor.z=dot(YIQVz,yiqaTempColor);
    rgbaTempColor=inverseYIQ*yiqaColor;
    dst.xyz=mix(rgbaColor.xyz,rgbaTempColor.xyz,factorx*0.25);
    dst.w=rgbaColor.w;
    fragColor.rgb=min(dst.rgb,dst.a);
    fragColor.a=dst.a;
    vec4 factor=mix(texColorX,fragColor,1.0);
    vec4 resultfinal = vec4(0);
    if(blendMode_v==0){
        resultfinal=(factor*bright)*texColor.a;
    }
    else if(blendMode_v==1){
        factor*=bright;
        vec4 c=factor+vec4(1.0)*(1.0-factor.a);
        resultfinal=vec4((texColor.rgb/texColor.a)*c.rgb,1.0)*texColor.a;
    }
    else if(blendMode_v==2){
        factor*=bright;
        resultfinal=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-factor.rgb)),1.0)*texColor.a;
    }
    else if(blendMode_v==3){
        factor*=bright;
        vec3 t=sk_smoothstep(0.5,0.5,texColor.rgb);
        vec3 result=t*(1.0-(1.0-2.0*(texColor.rgb-0.5))*(1.0-factor.rgb))+(1.0-t)*((2.0*texColor.rgb)*factor.rgb);
        resultfinal=vec4(result,texColor.a)*texColor.a;
    }
    else if(blendMode_v==4){
        vec3 colorBlend=vec3((texColor.rgb*rgb2yuv).r,(factor.rgb*rgb2yuv).gb)*yuv2rgb;
        resultfinal=vec4(colorBlend,texColor.a)*texColor.a;
    }
    else if(blendMode_v==5){
        factor*=bright;
        resultfinal=max(factor,texColor)*texColor.a;
    }
    else if(blendMode_v==6){
        factor*=bright;
        resultfinal=texColor/(1.0-factor)*texColor.a;
    }
    else if(blendMode_v==7){
        factor*=bright;
        resultfinal=(1.0-(1.0-texColor)/factor)*texColor.a;
    }
    else if(blendMode_v==8){
        factor*=bright;
        resultfinal=(texColor+factor)*texColor.a;
    }
    else if(blendMode_v==9){
        factor*=bright;
        resultfinal=(texColor+factor-1.0)*texColor.a;
    }
    else if(blendMode_v==10){
        vec3 t=sk_smoothstep(0.5,0.5,factor.rgb);
        vec3 linearLight=t*(texColor.rgb+2.0*(factor.rgb-0.5))+(1.0-t)*(texColor.rgb+2.0*factor.rgb-1.0);
        resultfinal=vec4(linearLight,texColor.a)*texColor.a;
    }
    else if(blendMode_v==11){
        factor*=bright;
        resultfinal=min(factor,texColor)*texColor.a;
    }
    else if(blendMode_v==12){
        factor*=bright;
        vec3 darkenColor=length(luminanceWeighting*factor.rgb)>length(luminanceWeighting*texColor.rgb)?texColor.rgb:factor.rgb;
        resultfinal=vec4(darkenColor,texColor.a)*texColor.a;
    }
    else if(blendMode_v==13){
        factor*=bright;
        vec3 lightenColor=length(luminanceWeighting*factor.rgb)>length(luminanceWeighting*texColor.rgb)?factor.rgb:texColor.rgb;
        resultfinal=vec4(lightenColor,texColor.a)*texColor.a;
    }
    else if(blendMode_v==14){
        factor*=bright;
        vec3 t=sk_smoothstep(0.5,0.5,factor.rgb);
        vec3 softLight=t*(1.0-(1.0-texColor.rgb)*(1.0-(factor.rgb-0.5)))+(1.0-t)*(texColor.rgb*(factor.rgb+0.5));
        resultfinal=vec4(softLight,texColor.a)*texColor.a;
    }
    else if(blendMode_v==15){
        factor*=bright;
        vec3 t=sk_smoothstep(0.5,0.5,texColor.rgb);
        vec3 softOver=t*(1.0-(1.0-texColor.rgb)*(1.0-(factor.rgb-0.5)))+(1.0-t)*(texColor.rgb*(factor.rgb+0.5));
        resultfinal=vec4(softOver,texColor.a)*texColor.a;
    }
    else if(blendMode_v==16){
        factor*=bright;
        vec3 t=sk_smoothstep(0.5,0.5,factor.rgb);
        vec3 hardLight=t*(1.0-(1.0-texColor.rgb)*(1.0-2.0*(factor.rgb-0.5)))+(1.0-t)*(texColor.rgb*(2.0*factor.rgb));
        resultfinal=vec4(hardLight,texColor.a)*texColor.a;
    }
    else if(blendMode_v==17){
        factor*=bright;
        vec3 hueB=hsv2rgb(vec3(rgb2hsv(factor.rgb).r,rgb2hsv(texColor.rgb).gb));
        resultfinal=vec4(hueB,texColor.a)*texColor.a;
    }
    else if(blendMode_v==18){
        factor*=bright;
        resultfinal=vec4(abs(texColor.rgb*texColor.a-factor.rgb),texColor.a);
    }
    else if(blendMode_v==19){
        factor*=bright;
        vec3 lumin=vec3((factor.rgb*rgb2yuv).r,(texColor.rgb*rgb2yuv).gb)*yuv2rgb;
        resultfinal=vec4(lumin,texColor.a)*texColor.a;
    }
    else if(blendMode_v==20){
        factor*=bright;
        vec3 bot_hsv=rgb2hsv(texColor.rgb);
        vec3 satBlend=hsv2rgb(vec3(bot_hsv.r,rgb2hsv(factor.rgb).g,bot_hsv.b));
        resultfinal=vec4(satBlend,texColor.a)*texColor.a;
    }
    else if(blendMode_v==21){
        factor*=bright;
        vec3 t=sk_smoothstep(0.5,0.5,factor.rgb);
        vec3 vividLight=t*(1.0-(1.0-texColor.rgb)*(2.0*(factor.rgb-0.5)))+(1.0-t)*(texColor.rgb*(1.0-2.0*factor.rgb));
        resultfinal=vec4(vividLight,texColor.a)*texColor.a;
    }
    else if(blendMode_v==22){
        factor*=bright;
        vec3 t=sk_smoothstep(0.5,0.5,factor.rgb);
        vec3 pinLight=t*(max(texColor.rgb,2.0*(factor.rgb-0.5)))+(1.0-t)*(min(texColor.rgb,2.0*factor.rgb));
        resultfinal=vec4(pinLight,texColor.a)*texColor.a;
    }
    else if(blendMode_v==23){
        factor*=bright;
        resultfinal=(texColor/factor)*texColor.a;
    }
    else if(blendMode_v==24){
        factor*=bright;
        resultfinal=(texColor-factor)*texColor.a;
    }
    else if(blendMode_v==25){
        factor*=bright;
        resultfinal=newLayer(texColor,factor)*texColor.a;
    }
    vec4 satriyhaidfx=mix(factor,resultfinal,alphab);
    _ac_out=mix(texColor,satriyhaidfx,alpha)*texColor.a;
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    vec3 _ac_c = fromLayer * vec3(layer * 0.5, 1.0);
    vec2 _ac_scale = vec2(length(fromLayer[0].xy), length(fromLayer[1].xy));
    acLayerSize = layer * _ac_scale;
    vec2 _ac_o = _ac_layerToNorm(vec2(0.0));
    vec2 _ac_ex = _ac_layerToNorm(vec2(1.0, 0.0)) - _ac_o;
    vec2 _ac_ey = _ac_layerToNorm(vec2(0.0, 1.0)) - _ac_o;
    acLayerToScreen = mat4(_ac_ex.x, _ac_ey.x, 0.0, _ac_o.x, _ac_ex.y, _ac_ey.y, 0.0, _ac_o.y, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0);
    blendMode_v = _ac_blendMode(blendMode_ix);
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    color1 = p_color1;
    color2 = p_color2;
    intensity = p_intensity;
    alpha = p_alpha;
    bright = p_bright;
    blendMode_ix = int(floor(p_blendMode_ix + 0.5));
    alphab = p_alphab;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
