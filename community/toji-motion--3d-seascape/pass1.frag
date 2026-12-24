// 3D Seascape - ported to AUREA GLSL from SkSL.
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
float nmode_on;
float camprog;
float camx;
float camy;
float progressa;
float SEA_HEIGHT;
float SEA_CHOPPY;
float SEA_FREQ;
vec4 SEA_BASE;
vec4 SEA_WATER_COLOR;
vec4 CSKY;
vec4 SKYCOLOR;
float NUM_STEPS;
float ITER_FRAGMENT;
float scale;
float progressc;
vec2 position;
float alpha;
float adaptive_on;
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
const float PI=3.14159265358;
const float EPSILON=1e-3;
const float KEY_SP=32.5/256.0;
mat2 octave_m=mat2(1.7,1.2,-1.2,1.4);
vec3 rgb2hsv(vec3 c){
    vec4 K=vec4(0.0,-1.0/3.0,2.0/3.0,-1.0);
    vec4 p=mix(vec4(c.bg,K.wz),vec4(c.gb,K.xy),step(c.b,c.g));
    vec4 q=mix(vec4(p.xyw,c.r),vec4(c.r,p.yzx),step(p.x,c.r));
    float d=q.x-min(q.w,q.y);
    float e=1.0e-10;
    return vec3(abs(q.z+(q.w-q.y)/(6.0*d+e)),d/(q.x+e),q.x);
}
vec3 hsv2rgb(vec3 c){
    vec4 K=vec4(1.0,2.0/3.0,1.0/3.0,3.0);
    vec3 p=abs(fract(c.xxx+K.xyz)*6.0-K.www);
    return c.z*mix(K.xxx,clamp(p-K.xxx,0.0,1.0),c.y);
}
mat3 fromEuler(vec3 ang){
    vec2 a1=vec2(sin(ang.x),cos(ang.x));
    vec2 a2=vec2(sin(ang.y),cos(ang.y));
    vec2 a3=vec2(sin(ang.z),cos(ang.z));
    mat3 m = mat3(0);
    m[0]=vec3(a1.y*a3.y+a1.x*a2.x*a3.x,a1.y*a2.x*a3.x+a3.y*a1.x,-a2.y*a3.x);
    m[1]=vec3(-a2.y*a1.x,a1.y*a2.y,a2.x);
    m[2]=vec3(a3.y*a1.x*a2.x+a1.y*a3.x,a1.x*a3.x-a1.y*a3.y*a2.x,a2.y*a3.y);
    return m;
}
float hash(vec2 p){
    float h=dot(p,vec2(127.1,311.7));
    return fract(sin(h)*83758.5453123);
}
float noise(in vec2 p){
    vec2 i=floor(p);
    vec2 f=fract(p);
    vec2 u=f*f*(3.0-2.0*f);
    return -1.0+2.0*mix(mix(hash(i+vec2(0.0,0.0)),hash(i+vec2(1.0,0.0)),u.x),mix(hash(i+vec2(0.0,1.0)),hash(i+vec2(1.0,1.0)),u.x),u.y);
}
float diffuse(vec3 n,vec3 l,float p){
    return sk_pow(dot(n,l)*0.4+0.6,p);
}
float specular(vec3 n,vec3 l,vec3 e,float s){
    float nrm=(s+8.0)/(3.1415*8.0);
    return sk_pow(max(dot(reflect(e,n),l),0.0),s)*nrm;
}
vec3 getSkyColor(vec3 e){
    e.y=max(e.y,0.0);
    vec3 ret = vec3(0);
    ret.x=sk_pow(1.0-e.y,2.0);
    ret.y=1.0-e.y;
    ret.z=0.6+(1.0-e.y)*0.4;
    ret*=SKYCOLOR.rgb;
    return ret;
}
float sea_octave(vec2 uv,float choppy){
    uv+=noise(uv);
    vec2 wv=1.0-abs(sin(uv));
    vec2 swv=abs(cos(uv));
    wv=mix(wv,swv,wv);
    return sk_pow(1.0-sk_pow(wv.x*wv.y,0.65),choppy);
}
float map(vec3 p){
    float freq=SEA_FREQ;
    float amp=SEA_HEIGHT;
    float choppy=SEA_CHOPPY;
    vec2 uv=p.xz;
    uv.x*=0.75;
    float d = 0.0,h=0.0;
    for(int i=0; i<2; i++){
        d=sea_octave((uv+(progressa*2.0))*freq,choppy);
        h+=d*amp;
        uv*=octave_m;
        freq*=1.9;
        amp*=0.22;
        choppy=mix(choppy,1.0,0.2);
    }
    return p.y-h;
}
float map_detailed(vec3 p){
    float freq=SEA_FREQ;
    float amp=SEA_HEIGHT;
    float choppy=SEA_CHOPPY;
    vec2 uv=p.xz;
    uv.x*=0.75;
    float d = 0.0,h=0.0;
    {
        int i=0;
        for(int _ac_l1=0; _ac_l1<7; _ac_l1++){
            if(_ac_l1>0){
                i++;
            }
            if(!(i<int(ITER_FRAGMENT)))break;
            {
                d=sea_octave((uv+(progressa*2.0))*freq,choppy);
                d+=sea_octave((uv-(progressa*2.0))*freq,choppy);
                h+=d*amp;
                uv*=octave_m/1.2;
                freq*=1.9;
                amp*=0.22;
                choppy=mix(choppy,1.0,0.2);
            }
        }
    }
    return p.y-h;
}
vec3 getSeaColor(vec3 p,vec3 n,vec3 l,vec3 eye,vec3 dist){
    float fresnel=1.0-max(dot(n,-eye),0.0);
    fresnel=sk_pow(fresnel,3.0)*0.45;
    vec3 reflected=getSkyColor(reflect(eye,n))*0.99;
    reflected*=CSKY.rgb;
    vec3 refracted=SEA_BASE.rgb+diffuse(n,l,80.0)*SEA_WATER_COLOR.rgb*0.27;
    vec3 color=mix(refracted,reflected,fresnel);
    float atten=max(1.0-dot(dist,dist)*0.001,0.0);
    color+=SEA_WATER_COLOR.rgb*(p.y-SEA_HEIGHT)*0.15*atten;
    color+=vec3(specular(n,l,eye,90.0))*0.5;
    return color;
}
vec3 getNormal(vec3 p,float eps){
    vec3 n = vec3(0);
    n.y=map_detailed(p);
    n.x=map_detailed(vec3(p.x+eps,p.y,p.z))-n.y;
    n.z=map_detailed(vec3(p.x,p.y,p.z+eps))-n.y;
    n.y=eps;
    return normalize(n);
}
float isKeyPressed(float key){
    return _ac_tex(vec2(key,1.0)).x;
}
float heightMapTracing(vec3 ori,vec3 dir,out vec3 p){
    float tm=0.0;
    float tx=500.0;
    float hx=map(ori+dir*tx);
    if(hx>0.0)return tx;
    float hm=map(ori+dir*tm);
    float tmid=0.0;
    {
        int i=0;
        for(int _ac_l2=0; _ac_l2<10; _ac_l2++){
            if(_ac_l2>0){
                i++;
            }
            if(!(i<int(NUM_STEPS)))break;
            {
                tmid=mix(tm,tx,hm/(hm-hx));
                p=ori+dir*tmid;
                float hmid=map(p);
                if(hmid<0.0){
                    tx=tmid;
                    hx=hmid;
                }
                else {
                    tm=tmid;
                    hm=hmid;
                }
            }
        }
    }
    return tmid;
}
void _ac_main(){
    if(1==0){
        _ac_out=_ac_tex(acScreenNorm.st);
    }
    else if(1==1){
        vec4 texColor=_ac_tex(acScreenNorm);
        vec2 TanRyu = vec2(0);
        if((adaptive_on>0.5)){
            TanRyu=acScreenNorm;
        }
        else {
            TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
            TanRyu.y*=acLayerSize.y/acLayerSize.x;
        }
        TanRyu/=scale;
        TanRyu*=rot2m((0.0)*0.0174533);
        TanRyu+=vec2((0.0+position.x),(0.0+position.y))*vec2(-1.0,1.0)/500.0;
        vec4 fragColor = vec4(0);
        vec2 uv=TanRyu;
        uv=uv*2.0-1.0;
        uv.x*=acScreenSize.x/acScreenSize.y;
        float time_=camprog*2.7;
        float roll=PI+progressc;
        float pitch=PI*1.021+(sin(1.0/2.0)+cos(1.0))/40.0+((200.0+camy)/acScreenSize.y-0.8)*PI/3.0;
        float yaw=camx/acScreenSize.x*PI*4.0;
        vec3 ang=vec3(roll,pitch,yaw);
        vec3 ori=vec3(0.0,3.5,time_*3.0);
        vec3 dir=normalize(vec3(uv.xy,-1.6));
        dir=normalize(dir)*fromEuler(ang);
        vec3 p = vec3(0);
        heightMapTracing(ori,dir,p);
        vec3 dist=p-ori;
        vec3 n=getNormal(p,dot(dist,dist)*(0.5/acScreenSize.x));
        vec3 light=normalize(vec3(0.0,1.0,0.8));
        vec3 skyColor=getSkyColor(dir);
        vec3 seaColor=getSeaColor(p,n,light,dir,dist);
        seaColor/=sqrt(sqrt(length(dist)));
        bool night = false;
        if((nmode_on>0.5)){
            seaColor*=seaColor*8.5;
            skyColor/=1.69;
            night=true;
        }
        else {
            seaColor*=sqrt(sqrt(seaColor))*4.0;
            skyColor*=1.05;
            skyColor-=0.03;
            night=false;
        }
        skyColor*=skyColor;
        vec3 seaHsv=rgb2hsv(seaColor);
        if(seaHsv.z>0.75&&length(dist)<50.0)seaHsv.z-=(0.9-seaHsv.z)*1.3;
        seaColor=hsv2rgb(seaHsv);
        vec3 color=mix(skyColor,seaColor,sk_pow(sk_smoothstep(0.0,-0.05,dir.y),0.3));
        fragColor=vec4(sk_pow(color,vec3(0.75)),1.0);
        vec3 hsv=rgb2hsv(fragColor.xyz);
        hsv.y+=0.131;
        hsv.z*=sqrt(hsv.z)*1.1;
        if(night){
            hsv.z-=0.045;
            hsv*=0.8;
            hsv.x+=0.12+hsv.z/100.0;
            hsv.y*=2.87;
        }
        else {
            hsv.z*=0.9;
            hsv.x-=hsv.z/10.0;
            hsv.x+=0.02+hsv.z/50.0;
            hsv.z*=1.01;
            hsv.y+=0.07;
        }
        fragColor.xyz=hsv2rgb(hsv);
        _ac_out=mix(texColor,fragColor,alpha)*texColor.a;
    }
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
    nmode_on = p_nmode_on;
    camprog = p_camprog;
    camx = p_camx;
    camy = p_camy;
    progressa = p_progressa;
    SEA_HEIGHT = p_SEA_HEIGHT;
    SEA_CHOPPY = p_SEA_CHOPPY;
    SEA_FREQ = p_SEA_FREQ;
    SEA_BASE = p_SEA_BASE;
    SEA_WATER_COLOR = p_SEA_WATER_COLOR;
    CSKY = p_CSKY;
    SKYCOLOR = p_SKYCOLOR;
    NUM_STEPS = p_NUM_STEPS;
    ITER_FRAGMENT = p_ITER_FRAGMENT;
    scale = p_scale;
    progressc = degrees(p_progressc);
    position = p_position;
    alpha = p_alpha;
    adaptive_on = p_adaptive_on;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
