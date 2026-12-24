// Fake 3D - ported to AUREA GLSL from SkSL.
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
vec4 colorx;
float progresse;
vec2 position;
float progressb;
float progressd;
float scale;
float bright;
float alpha;
float angle;
float adaptive_on;
vec4 color1;
vec4 color2;
int blendMode;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 acLayerSize = vec2(0);
vec2 acLayerCenter = vec2(0);
vec2 acLayerCenterNorm = vec2(0);
vec2 acLayerPivot = vec2(0);
mat4 acLayerToScreen = mat4(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec2 _ac_layerToNorm(vec2 uv) { vec3 a = fromLayer * vec3(vec2(uv.x, 1.0 - uv.y) * layer, 1.0); return _ac_norm(a.xy / a.z - screen.xy); }
mat2 rot2m(float a){
    float s=sin(a);
    float c=cos(a);
    return mat2(c,-s,s,c);
}
vec2 l2s(vec2 v){
    return (vec4(v,0.0,1.0)*acLayerToScreen).xy;
}
const float PI=3.1415;
const vec3 BackgroundColor=vec3(0.0,0.0,0.0);
float map(vec3 p);
vec3 approxNormal(vec3 pos){
    float epsilon=0.001;
    vec2 t=vec2(0.0,epsilon);
    vec3 n=vec3(map(pos+t.yxx)-map(pos-t.yxx),map(pos+t.xyx)-map(pos-t.xyx),map(pos+t.xxy)-map(pos-t.xxy));
    return normalize(n);
}
float sdBox(vec3 p,vec3 boxDims){
    vec3 d=abs(p)-boxDims;
    return min(max(d.x,max(d.y,d.z)),0.0)+length(max(d,0.0));
}
float map(vec3 p){
    float d=99999.0;
    float c=cos(progressb*p.z);
    float s=sin(progressb*p.z);
    mat2 m=mat2(c,-s,s,c);
    p=vec3(m*p.xy,p.z);
    p=mod(p,progresse)-0.5*progresse;
    d=min(d,sdBox(p,vec3(0.5*progresse,progressd,progressd)));
    d=min(d,sdBox(p,vec3(progressd,0.5*progresse,progressd)));
    d=min(d,sdBox(p,vec3(progressd,progressd,0.5*progresse)));
    return d;
}
vec3 getColor(vec3 rayPos,vec3 rayDir){
    vec3 color=BackgroundColor;
    float total_dist=0.0;
    float d = 0.0;
    int iters=0;
    for(int i=0; i<128; ++i){
        ++iters;
        d=map(rayPos);
        rayPos+=d*rayDir;
        total_dist+=d;
        if(d<0.0001){
            break;
        }
    }
    if(d<0.001){
        float iter_factor=float(iters)/128.0;
        color=(vec3(1.0-(vec3(colorx.rgb)+vec3(0.28,0.28,0.28))*0.9))*vec3(1.0-iter_factor);
        float bg_mix_factor=max(0.0,total_dist/100.0);
        color=mix(color,BackgroundColor,bg_mix_factor);
        color=vec3(1.0)-color*18.0;
    }
    return color;
}
vec3 camRail(float t){
    return vec3(0.0,0.0,t);
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec2 TanRyu = vec2(0);
    if((adaptive_on>0.5)){
        TanRyu=acScreenNorm;
    }
    else {
        TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
        TanRyu.y*=acLayerSize.y/acLayerSize.x;
    }
    TanRyu/=scale;
    TanRyu*=rot2m(angle*0.0174533);
    TanRyu+=position*vec2(-1.0,1.0)/500.0;
    vec4 result = vec4(0);
    vec2 uv=TanRyu;
    float aspect=acScreenSize.x/acScreenSize.y;
    uv-=0.5;
    uv.x=aspect*uv.x;
    vec3 camPos=camRail(1.0*50.0);
    vec3 camTarget=camRail(1.0*1.0+0.1);
    vec3 camUp=vec3(0.0,1.0,0.0);
    vec3 camDir=normalize(camTarget-camPos);
    vec3 camRight=normalize(cross(camUp,camDir));
    camUp=normalize(cross(camDir,camRight));
    vec3 rayPos=camPos;
    vec3 rayDir=normalize(camDir+uv.x*camRight+uv.y*camUp);
    vec3 color=getColor(rayPos,rayDir);
    result=vec4(color,1.0);
    const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
    vec4 gradmap = vec4(0);
    float luminance=dot(result.rgb,luminanceWeighting);
    gradmap=mix(color1,color2,luminance)*result.a;
    vec4 factor=mix(texColorX,result,alpha);
    vec4 resultfinal = vec4(0);
    if(blendMode==0){
        resultfinal=(factor*bright)*texColor.a;
    }
    else if(blendMode==1){
        factor*=bright;
        vec4 c=factor+vec4(1.0)*(1.0-factor.a);
        resultfinal=vec4((texColor.rgb/texColor.a)*c.rgb,1.0)*texColor.a;
    }
    else if(blendMode==2){
        factor*=bright;
        resultfinal=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-factor.rgb)),1.0)*texColor.a;
    }
    _ac_out=resultfinal;
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    vec3 _ac_c = fromLayer * vec3(layer * 0.5, 1.0);
    vec2 _ac_scale = vec2(length(fromLayer[0].xy), length(fromLayer[1].xy));
    acLayerSize = layer * _ac_scale;
    acLayerCenter = _ac_c.xy / _ac_c.z - screen.xy;
    acLayerPivot = acLayerCenter;
    acLayerCenterNorm = _ac_norm(acLayerCenter);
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
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    colorx = p_colorx;
    progresse = p_progresse;
    position = p_position;
    progressb = p_progressb;
    progressd = p_progressd;
    scale = p_scale;
    bright = p_bright;
    alpha = p_alpha;
    angle = degrees(p_angle);
    adaptive_on = p_adaptive_on;
    color1 = p_color1;
    color2 = p_color2;
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
