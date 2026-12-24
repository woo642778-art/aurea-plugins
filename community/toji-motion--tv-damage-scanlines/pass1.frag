// TV Damage + Scanlines - ported to AUREA GLSL from SkSL.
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
float alpha;
float scalinesOpt;
float scalinesOpta;
float scalinesOptb;
float bottomStaticOpt;
float rgbOffsetOpt;
float horzFuzzOpt;
float seed;
float ggg;
float wave;
float hardoff;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }
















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
vec3 mod289(vec3 x){
    return x-floor(x*(1.0/289.0))*289.0;
}
vec2 mod289(vec2 x){
    return x-floor(x*(1.0/289.0))*289.0;
}
vec3 permute(vec3 x){
    return mod289(((x*34.0)+1.0)*x);
}
float snoise(vec2 v){
    const vec4 C=vec4(0.211324865405187,0.366025403784439,-0.577350269189626,0.024390243902439);
    vec2 i=floor(v+dot(v,C.yy));
    vec2 x0=v-i+dot(i,C.xx);
    vec2 i1 = vec2(0);
    i1=(x0.x>x0.y)?vec2(1.0,0.0):vec2(0.0,1.0);
    vec4 x12=x0.xyxy+C.xxzz;
    x12.xy-=i1;
    i=mod289(i);
    vec3 p=permute(permute(i.y+vec3(0.0,i1.y,1.0))+i.x+vec3(0.0,i1.x,1.0));
    vec3 m=max(0.5-vec3(dot(x0,x0),dot(x12.xy,x12.xy),dot(x12.zw,x12.zw)),0.0);
    m=m*m;
    m=m*m;
    vec3 x=2.0*fract(p*C.www)-1.0;
    vec3 h=abs(x)-0.5;
    vec3 ox=floor(x+0.5);
    vec3 a0=x-ox;
    m*=1.79284291400159-0.85373472095314*(a0*a0+h*h);
    vec3 g = vec3(0);
    g.x=a0.x*x0.x+h.x*x0.y;
    g.yz=a0.yz*x12.xz+h.yz*x12.yw;
    return 130.0*dot(m,g);
}
float staticV(vec2 TanRyu){
    float staticHeight=snoise(vec2(9.0,1.0*1.2+3.0))*0.3+5.0;
    float staticAmount=snoise(vec2(1.0,1.0*1.2-6.0))*0.1+0.3;
    float staticStrength=snoise(vec2(-9.75,1.0*0.6-3.0))*2.0+2.0;
    return (1.0-step(snoise(vec2(5.0*sk_pow(1.0,2.0)+sk_pow(TanRyu.x*7.0,1.2),sk_pow((mod(1.0,100.0)+100.0)*TanRyu.y*0.3+3.0,staticHeight))),staticAmount))*staticStrength;
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec2 TanRyu=acScreenNorm;
    TanRyu-=0.5;
    TanRyu.x*=acScreenSize.x/acScreenSize.y;
    TanRyu/=1.0;
    TanRyu.x/=acScreenSize.x/acScreenSize.y;
    TanRyu+=0.5;
    float rad=0.0*0.0174533;
    vec2 v=normalize(vec2(cos(rad),-sin(rad)));
    vec4 result = vec4(0);
    float jerkOffset=(1.0-step(snoise(vec2(1.0*1.3,5.0)),0.8))*0.05;
    float fuzzOffset=snoise(vec2(seed*15.0,TanRyu.y*80.0))*0.1;
    float largeFuzzOffset=snoise(vec2(wave*1.0,TanRyu.y*25.0))*ggg;
    float vertMovementOn=(1.0-step(snoise(vec2(1.0*0.2,8.0)),0.4))*1.0;
    float vertJerk=(1.0-step(snoise(vec2(1.0*1.5,5.0)),0.6))*1.0;
    float vertJerk2=(1.0-step(snoise(vec2(1.0*5.5,5.0)),0.2))*1.0;
    float yOffset=abs(sin(1.0)*4.0)*vertMovementOn+vertJerk*vertJerk2*0.3;
    float y=mod(TanRyu.y+yOffset,hardoff);
    float xOffset=(fuzzOffset+largeFuzzOffset)*horzFuzzOpt;
    float staticVal=0.0;
    for(float y=-1.0; y<=1.0; y+=1.0){
        float maxDist=5.0/200.0;
        float dist=y/200.0;
        staticVal+=staticV(vec2(TanRyu.x,TanRyu.y+dist))*(maxDist-abs(dist))*1.7;
    }
    staticVal*=bottomStaticOpt;
    float red=_ac_tex(vec2(TanRyu.x+xOffset-0.01*rgbOffsetOpt,y)).r+staticVal;
    float green=_ac_tex(vec2(TanRyu.x+xOffset,y)).g+staticVal;
    float blue=_ac_tex(vec2(TanRyu.x+xOffset+0.01*rgbOffsetOpt,y)).b+staticVal;
    vec3 color=vec3(red,green,blue);
    float scanline=sin(TanRyu.y*scalinesOptb)*scalinesOpta*scalinesOpt;
    color-=scanline;
    result=vec4(color,1.0);
    vec4 texColorOri=_ac_tex(acScreenNorm);
    vec4 final=result*texColor.a;
    _ac_out=mix(texColor,final,alpha);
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
    alpha = p_alpha;
    scalinesOpt = p_scalinesOpt;
    scalinesOpta = p_scalinesOpta;
    scalinesOptb = p_scalinesOptb;
    bottomStaticOpt = p_bottomStaticOpt;
    rgbOffsetOpt = p_rgbOffsetOpt;
    horzFuzzOpt = p_horzFuzzOpt;
    seed = p_seed;
    ggg = p_ggg;
    wave = p_wave;
    hardoff = p_hardoff;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
