// Glitch RGB - ported to AUREA GLSL from SkSL.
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
float progressd;
float progressb;
float progressa;
float progressc;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 acLayerSize = vec2(0);
vec2 acLayerNorm = vec2(0);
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
float random2d(vec2 n){
    return fract(sin(dot(n,vec2(12.9898,4.1414)))*43758.5453);
}
float randomRange(in vec2 seed,in float min,in float max){
    return min+random2d(seed)*(max-min);
}
float insideRange(float v,float bottom,float top){
    return step(bottom,v)-step(top,v);
}
void _ac_main(){
    if(progressb<=0.0){
        _ac_out=_ac_tex(acScreenNorm);
    }
    else if(progressb>=0.0001){
        vec2 TanRyu=acLayerNorm;
        TanRyu-=0.5;
        TanRyu+=0.5;
        TanRyu.x*=acLayerSize.x/acLayerSize.y;
        TanRyu.x/=acLayerSize.x/acLayerSize.y;
        TanRyu/=1.0;
        vec2 sampleCoord=l2s(TanRyu);
        vec4 texColor=_ac_tex(sampleCoord);
        vec4 result = vec4(0);
        float time_=floor(progressa*0.6*60.0);
        vec2 uv=sampleCoord;
        vec3 outCol=_ac_tex(uv).rgb;
        float maxOffset=progressb/2.0;
        {
            float i=0.0;
            for(int _ac_l1=0; _ac_l1<1002; _ac_l1++){
                if(_ac_l1>0){
                    i+=1.0;
                }
                if(!(i<10.0*progressb))break;
                {
                    float sliceY=random2d(vec2(time_,2345.0+float(i)));
                    float sliceH=random2d(vec2(time_,9035.0+float(i)))*progressd;
                    float hOffset=randomRange(vec2(time_,9625.0+float(i)),-maxOffset,maxOffset);
                    vec2 uvOff=uv;
                    uvOff.x+=hOffset;
                    if(insideRange(uv.y,sliceY,fract(sliceY+sliceH))==1.0){
                        outCol=_ac_tex(uvOff).rgb;
                    }
                }
            }
        }
        float maxColOffset=progressc/6.0;
        float rnd=random2d(vec2(time_,9545.0));
        vec2 colOffset=vec2(randomRange(vec2(time_,9545.0),-maxColOffset,maxColOffset),randomRange(vec2(time_,7205.0),-maxColOffset,maxColOffset));
        if(rnd<0.33){
            outCol.r=_ac_tex(uv+colOffset).r;
        }
        else if(rnd<0.66){
            outCol.g=_ac_tex(uv+colOffset).g;
        }
        else {
            outCol.b=_ac_tex(uv+colOffset).b;
        }
        result=vec4(outCol,1.0);
        vec4 factor=result*texColor.a;
        _ac_out=mix(texColor,factor,1.0);
    }
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    vec3 _ac_c = fromLayer * vec3(layer * 0.5, 1.0);
    vec2 _ac_scale = vec2(length(fromLayer[0].xy), length(fromLayer[1].xy));
    acLayerSize = layer * _ac_scale;
    vec3 _ac_w = toLayer * vec3(coord, 1.0);
    acLayerNorm = (_ac_w.xy / _ac_w.z) / max(layer, vec2(1.0));
    acLayerNorm.y = 1.0 - acLayerNorm.y;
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
    progressd = p_progressd;
    progressb = p_progressb;
    progressa = p_progressa;
    progressc = p_progressc;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
