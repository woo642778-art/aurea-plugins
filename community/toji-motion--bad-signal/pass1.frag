// Bad Signal - ported to AUREA GLSL from SkSL.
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
vec4 sk_i0(vec2 p) { vec4 c = textureLod(getFile(tx_i0), p / vec2(500.0, 249.0), 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 sk_i1(vec2 p) { vec4 c = textureLod(getFile(tx_i1), p / vec2(1024.0, 576.0), 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 screen;
float time;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
int typeX;
float greyscale_on;
float autop_on;
float autod_on;
float progressx;
float progressd;
float progressb;
float progressc;
float alpha;
int blendMode;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
float acTime = 0.0;
vec2 acLayerSize = vec2(0);
mat4 acLayerToScreen = mat4(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec4 _ac_img_i0(vec2 uv) { return vec4(sk_i0(uv)); }
vec4 _ac_img_i1(vec2 uv) { return vec4(sk_i1(uv)); }
vec2 _ac_layerToNorm(vec2 uv) { vec3 a = fromLayer * vec3(vec2(uv.x, 1.0 - uv.y) * layer, 1.0); return _ac_norm(a.xy / a.z - screen.xy); }
mat2 rot2m(float a){
    float s=sin(a);
    float c=cos(a);
    return mat2(c,-s,s,c);
}
vec2 l2s(vec2 v){
    return (vec4(v,0.0,1.0)*acLayerToScreen).xy;
}
float greyScale(in vec3 col){
    return dot(col,vec3(0.2126,0.7152,0.0722));
}
float noise(vec2 p){
    float s = 0.0;
    if(typeX==0){
        s=_ac_img_i1(vec2(1.0,2.0*cos(1.0))*0.1*8.0+p*1.0).x;
    }
    else if(typeX==1){
        s=_ac_img_i0(vec2(1.0,2.0*cos(1.0))*0.1*8.0+p*1.0).x;
    }
    s*=s;
    return s;
}
float onOff(float a,float b,float c){
    float PROGO=(autop_on>0.5)?progressx+(acTime*0.5):progressx;
    return step(c,sin(PROGO+a*cos(PROGO*b)));
}
float ramp(float y,float start,float end){
    float inside=step(start,y)-step(end,y);
    float fact=(y-start)/(end-start)*inside;
    return (1.0-fact)*inside;
}
float stripes(vec2 uv){
    float EVO=(autod_on>0.5)?progressd+(acTime*1.25):progressd;
    float noi=noise(uv*vec2(0.5,1.0)+vec2(1.0,3.0));
    return ramp(mod(uv.y*4.0+EVO/2.0+sin(EVO+sin(EVO*0.63)),1.0),0.5,0.6)*noi;
}
vec3 getVideo(vec2 uv){
    vec2 look=uv;
    float PROG=(autop_on>0.5)?progressx+(acTime*0.5):progressx;
    float window=1.0/(1.0+20.0*(look.y-mod(PROG/4.0,1.0))*(look.y-mod(PROG/4.0,1.0)));
    look.x=look.x+sin(look.y*10.0+PROG)/50.0*onOff(4.0,4.0,0.3)*(1.0+cos(PROG*80.0))*window;
    float vShift=0.4*onOff(2.0,3.0,0.9)*(sin(PROG)*sin(PROG*20.0)+(0.5+0.1*sin(PROG*200.0)*cos(PROG)));
    look.y=mod(look.y+vShift,1.0);
    vec3 video=_ac_tex(look).rgb;
    if((greyscale_on>0.5))video=vec3(greyScale(video));
    return video;
}
vec2 screenDistort(vec2 uv){
    uv-=vec2(0.5,0.5);
    uv=uv*1.2*(1.0/1.2+2.0*uv.x*uv.x*uv.y*uv.y);
    uv+=vec2(0.5,0.5);
    return uv;
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 result = vec4(0);
    vec2 uv=acScreenNorm.st;
    uv=screenDistort(uv);
    vec3 video=getVideo(uv);
    float BLINK=(autod_on>0.5)?progressb+(acTime*0.5):progressb;
    float SLINES=(autod_on>0.5)?progressc+(acTime*0.5):progressc;
    float vigAmt=3.0+0.3*sin(1.0+5.0*cos(BLINK*5.0));
    float vignette=(1.0-vigAmt*(uv.y-0.5)*(uv.y-0.5))*(1.0-vigAmt*(uv.x-0.5)*(uv.x-0.5));
    video+=stripes(uv);
    video+=noise(uv*2.0)/2.0;
    video*=vignette;
    video*=(12.0+mod(uv.y*30.0+SLINES,1.0))/13.0;
    result=vec4(video,alpha);
    vec4 factor=result;
    vec4 resultfinal = vec4(0);
    if(blendMode==0){
        factor*=texColor.a;
        resultfinal=factor+(texColor*(1.0-factor.a));
    }
    else if(blendMode==1){
        vec4 c=factor+vec4(1.0)*(1.0-factor.a);
        resultfinal=vec4((texColor.rgb/texColor.a)*c.rgb,1.0)*texColor.a;
    }
    else if(blendMode==2){
        resultfinal=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-factor.rgb)),1.0)*texColor.a;
    }
    _ac_out=mix(texColor,resultfinal,1.0)*texColor.a;
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    acTime = time;
    vec3 _ac_c = fromLayer * vec3(layer * 0.5, 1.0);
    vec2 _ac_scale = vec2(length(fromLayer[0].xy), length(fromLayer[1].xy));
    acLayerSize = layer * _ac_scale;
    vec2 _ac_o = _ac_layerToNorm(vec2(0.0));
    vec2 _ac_ex = _ac_layerToNorm(vec2(1.0, 0.0)) - _ac_o;
    vec2 _ac_ey = _ac_layerToNorm(vec2(0.0, 1.0)) - _ac_o;
    acLayerToScreen = mat4(_ac_ex.x, _ac_ey.x, 0.0, _ac_o.x, _ac_ex.y, _ac_ey.y, 0.0, _ac_o.y, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0);
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    time = aurea.time.x;
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    typeX = int(floor(p_typeX + 0.5));
    greyscale_on = p_greyscale_on;
    autop_on = p_autop_on;
    autod_on = p_autod_on;
    progressx = p_progressx;
    progressd = p_progressd;
    progressb = p_progressb;
    progressc = p_progressc;
    alpha = p_alpha;
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
