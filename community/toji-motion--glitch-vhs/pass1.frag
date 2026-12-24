// Glitch VHS - ported to AUREA GLSL from SkSL.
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
float progressa;
float AMOUNT;
float alpha;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 acLayerSize = vec2(0);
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
float sat(float t){
    return clamp(t,0.0,1.0);
}
vec2 sat(vec2 t){
    return clamp(t,0.0,1.0);
}
float remap(float t,float a,float b){
    return sat((t-a)/(b-a));
}
float linterp(float t){
    return sat(1.0-abs(2.0*t-1.0));
}
vec3 spectrum_offset(float t){
    float t0=3.0*t-1.5;
    return clamp(vec3(-t0,1.0-abs(t0),t0),0.0,1.0);
}
float rand(vec2 n){
    return fract(sin(dot(n.xy,vec2(12.9898,78.233)))*43758.5453);
}
float srand(vec2 n){
    return rand(n)*2.0-1.0;
}
float mytrunc(float x,float num_levels){
    return floor(x*num_levels)/num_levels;
}
vec2 mytrunc(vec2 x,float num_levels){
    return floor(x*num_levels)/num_levels;
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec2 TanRyu = vec2(0);
    TanRyu=acScreenNorm;
    vec4 result = vec4(0);
    float aspect=acScreenSize.x/acScreenSize.y;
    vec2 uv=TanRyu;
    float time_=mod(progressa,32.0);
    float GLITCH=0.1+0.0/TanRyu.x;
    float gnm=sat(GLITCH);
    float rnd0=rand(mytrunc(vec2(time_,time_),6.0));
    float r0=sat((1.0-gnm)*0.7+rnd0);
    float rnd1=rand(vec2(mytrunc(uv.x,10.0*r0),time_));
    float r1=0.5-0.5*gnm+rnd1;
    r1=1.0-max(0.0,((r1<1.0)?r1:0.9999999));
    float rnd2=rand(vec2(mytrunc(uv.y,40.0*r1),time_));
    float r2=sat(rnd2);
    float rnd3=rand(vec2(mytrunc(uv.y,10.0*r0),time_));
    float r3=(1.0-sat(rnd3+0.8))-0.1;
    float pxrnd=rand(uv+time_);
    float ofs=0.05*r2*GLITCH*(rnd0>0.5?1.0:-1.0);
    ofs+=0.5*pxrnd*ofs;
    uv.y+=0.1*r3*GLITCH;
    float RCP_NUM_SAMPLES_F=1.0/AMOUNT;
    vec4 sum=vec4(0.0);
    vec3 wsum=vec3(0.0);
    {
        int i=0;
        for(int _ac_l1=0; _ac_l1<52; _ac_l1++){
            if(_ac_l1>0){
                ++i;
            }
            if(!(i<int(AMOUNT)))break;
            {
                float t=float(i)*RCP_NUM_SAMPLES_F;
                uv.x=sat(uv.x+ofs*t);
                vec4 samplecol=_ac_tex(uv);
                vec3 s=spectrum_offset(t);
                samplecol.rgb=samplecol.rgb*s;
                sum+=samplecol;
                wsum+=s;
            }
        }
    }
    sum.rgb/=wsum;
    sum.a*=RCP_NUM_SAMPLES_F;
    result.a=sum.a;
    result.rgb=sum.rgb;
    vec4 factor=mix(texColorX,result,1.0);
    vec4 resultfinal=(factor*1.0)*texColor.a;
    _ac_out=mix(texColor,resultfinal,alpha);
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
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    progressa = p_progressa;
    AMOUNT = p_AMOUNT;
    alpha = p_alpha;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
