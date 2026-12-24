// Glitch Noise - ported to AUREA GLSL from SkSL.
// Source: Toji Motion and Tanryu, collected by anxyis. Licence: GPL-3.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return textureLod(fb2, p / aurea.region.zw, 0.0); }
vec4 screen;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
float progress;
float xxc;
float xxd;
float xxf;
float xxh;
float iter;
float alpha;
float xxi;
float xxj;
float xxk;
float xxl;
float xxm;
float xxn;
float xxo;
float xxp;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }




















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
float random(vec2 st){
    return fract(sin(dot(st.xy,vec2(12.9898,78.233)))*43758.5453123);
}
float rand(vec2 n){
    return fract(sin(dot(n,vec2(12.9898,4.1414)))*43758.5453);
}
vec3 mod289(vec3 x){
    return x-floor(x*(1.0/289.0))*289.0;
}
vec4 mod289(vec4 x){
    return x-floor(x*(1.0/289.0))*289.0;
}
vec4 permute(vec4 x){
    return mod289(((x*34.0)+1.0)*x);
}
vec4 taylorInvSqrt(vec4 r){
    return 1.79284291400159-0.85373472095314*r;
}
float snoise3(vec3 v){
    const vec2 C=vec2(1.0/6.0,1.0/3.0);
    const vec4 D=vec4(0.0,0.5,1.0,2.0);
    vec3 i=floor(v+dot(v,C.yyy));
    vec3 x0=v-i+dot(i,C.xxx);
    vec3 g=step(x0.yzx,x0.xyz);
    vec3 l=1.0-g;
    vec3 i1=min(g.xyz,l.zxy);
    vec3 i2=max(g.xyz,l.zxy);
    vec3 x1=x0-i1+C.xxx;
    vec3 x2=x0-i2+C.yyy;
    vec3 x3=x0-D.yyy;
    i=mod289(i);
    vec4 p=permute(permute(permute(i.z+vec4(0.0,i1.z,i2.z,1.0))+i.y+vec4(0.0,i1.y,i2.y,1.0))+i.x+vec4(0.0,i1.x,i2.x,1.0));
    float n_=0.142857142857;
    vec3 ns=n_*D.wyz-D.xzx;
    vec4 j=p-49.0*floor(p*ns.z*ns.z);
    vec4 x_=floor(j*ns.z);
    vec4 y_=floor(j-xxd*x_);
    vec4 x=x_*ns.x+ns.yyyy;
    vec4 y=y_*ns.x+ns.yyyy;
    vec4 h=1.0-abs(x)-abs(y);
    vec4 b0=vec4(x.xy,y.xy);
    vec4 b1=vec4(x.zw,y.zw);
    vec4 s0=floor(b0)*2.0+1.0;
    vec4 s1=floor(b1)*2.0+1.0;
    vec4 sh=-step(h,vec4(0.0));
    vec4 a0=b0.xzyw+s0.xzyw*sh.xxyy;
    vec4 a1=b1.xzyw+s1.xzyw*sh.zzww;
    vec3 p0=vec3(a0.xy,h.x);
    vec3 p1=vec3(a0.zw,h.y);
    vec3 p2=vec3(a1.xy,h.z);
    vec3 p3=vec3(a1.zw,h.w);
    vec4 norm=taylorInvSqrt(vec4(dot(p0,p0),dot(p1,p1),dot(p2,p2),dot(p3,p3)));
    p0*=norm.x;
    p1*=norm.y;
    p2*=norm.z;
    p3*=norm.w;
    vec4 m=max(0.6-vec4(dot(x0,x0),dot(x1,x1),dot(x2,x2),dot(x3,x3)),0.0);
    m=m*m;
    return 42.0*dot(m*m,vec4(dot(p0,x0),dot(p1,x1),dot(p2,x2),dot(p3,x3)));
}
void _ac_main(){
    if(1==0){
        _ac_out=_ac_tex(acScreenNorm.st);
    }
    else if(1==1){
        vec4 texColor=_ac_tex(acScreenNorm);
        vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
        vec2 iRes=vec2(acScreenSize.x,acScreenSize.y);
        vec2 TanRyu = vec2(0);
        TanRyu=acScreenNorm;
        vec4 fragColor = vec4(0);
        float interval=xxc;
        float time_=progress;
        float strength=sk_smoothstep(interval*0.5,interval,interval-mod(time_,interval));
        vec2 shake=vec2(strength*8.0+0.5)*vec2(random(vec2(time_))*2.0-1.0,random(vec2(time_*2.0))*2.0-1.0)/iRes;
        float y=TanRyu.y*acScreenSize.y;
        float rgbWave=(snoise3(vec3(0.0,y*xxf,time_*400.0))*(2.0+strength*32.0)*snoise3(vec3(0.0,y*0.02,time_*200.0))*(1.0+strength*4.0)+step(0.9995,sin(y*0.005+time_*1.6))*12.0+step(0.9999,sin(y*0.005+time_*2.0))*-18.0)/acScreenSize.x;
        float rgbDiff=(6.0+sin(time_*500.0+TanRyu.y*40.0)*(20.0*strength+1.0))/acScreenSize.x;
        float rgbUvX=TanRyu.x+rgbWave;
        float r=_ac_tex(vec2(rgbUvX+rgbDiff,TanRyu.y)+shake).r;
        float g=_ac_tex(vec2(rgbUvX,TanRyu.y)+shake).g;
        float b=_ac_tex(vec2(rgbUvX-rgbDiff,TanRyu.y)+shake).b;
        float whiteNoise=(random(TanRyu+mod(time_,10.0))*2.0-1.0)*(0.15+strength*xxh);
        float bnTime=floor(time_*20.0)*xxi;
        float noiseX=step((snoise3(vec3(0.0,TanRyu.x*3.0,bnTime))+1.0)/xxj,0.12+strength*0.3);
        float noiseY=step((snoise3(vec3(0.0,TanRyu.y*3.0,bnTime))+1.0)/xxk,0.12+strength*0.3);
        float bnMask=noiseX*noiseY;
        float bnUvX=TanRyu.x+sin(bnTime)*xxl+rgbWave;
        float bnR=_ac_tex(vec2(bnUvX+rgbDiff,TanRyu.y)).r*bnMask;
        float bnG=_ac_tex(vec2(bnUvX,TanRyu.y)).g*bnMask;
        float bnB=_ac_tex(vec2(bnUvX-rgbDiff,TanRyu.y)).b*bnMask;
        vec4 blockNoise=vec4(bnR,bnG,bnB,1.0);
        float bnTime2=floor(time_*25.0)*300.0;
        float noiseX2=step((snoise3(vec3(0.0,TanRyu.x*xxm,bnTime2))+1.0)/2.0,0.12+strength*xxo);
        float noiseY2=step((snoise3(vec3(0.0,TanRyu.y*xxn,bnTime2))+1.0)/2.0,0.12+strength*xxp);
        float bnMask2=noiseX2*noiseY2;
        float bnR2=_ac_tex(vec2(bnUvX+rgbDiff,TanRyu.y)).r*bnMask2;
        float bnG2=_ac_tex(vec2(bnUvX,TanRyu.y)).g*bnMask2;
        float bnB2=_ac_tex(vec2(bnUvX-rgbDiff,TanRyu.y)).b*bnMask2;
        vec4 blockNoise2=vec4(bnR2,bnG2,bnB2,1.0);
        float waveNoise=(sin(TanRyu.y*1200.0)+1.0)/2.0*(0.15+strength*0.2);
        fragColor=vec4(r,g,b,1.0)*(1.0-bnMask-bnMask2)+(whiteNoise+blockNoise+blockNoise2-waveNoise);
        vec4 factor=mix(texColorX,fragColor,1.0);
        vec4 resultfinal = vec4(0);
        resultfinal=(max(factor,texColor)*1.0)*texColor.a;
        _ac_out=mix(texColor,resultfinal,alpha);
    }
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
    progress = p_progress;
    xxc = p_xxc;
    xxd = p_xxd;
    xxf = p_xxf;
    xxh = p_xxh;
    iter = p_iter;
    alpha = p_alpha;
    xxi = p_xxi;
    xxj = p_xxj;
    xxk = p_xxk;
    xxl = p_xxl;
    xxm = p_xxm;
    xxn = p_xxn;
    xxo = p_xxo;
    xxp = p_xxp;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
