// Chromatic Lensflare - ported to AUREA GLSL from SkSL.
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
float time;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
float WITHHALO_on;
float autop_on;
vec2 position;
float xxb;
float scale;
float xxc;
float SMALLENS_on;
float BIGLENS_on;
float xxa;
float flares;
float halos;
float inners;
float alpha;
vec2 stretch;
float angle;
vec4 colorlens;
int blendMode_ix;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }























int blendMode_v = 0;
int _ac_blendMode(int k) { if (k == 0) return 0; if (k == 1) return 3; if (k == 2) return 1; return 2; }
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
float acTime = 0.0;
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
const float PI=3.1415925358;
float safety_sin(in float x){
    return sin(mod(x,PI));
}
float saturatef(in float x){
    return clamp(x,0.0,1.0);
}
vec3 saturatev(in vec3 x){
    return clamp(x,0.0,1.0);
}
vec2 rotate(in vec2 p,float r){
    float s=sin(r);
    float c=cos(r);
    return mat2(c,-s,s,c)*p;
}
float rand(in vec2 p){
    return fract(safety_sin(dot(p,vec2(12.9898,78.233)))*43758.5453);
}
float rand(in vec2 p,in float t){
    return fract(safety_sin(dot(p,vec2(12.9898,78.233)))*43758.5453+t);
}
float noise(in vec2 x){
    vec2 i=floor(x);
    vec2 f=fract(x);
    vec4 h = vec4(0);
    f=f*f*(f*-2.0+3.0);
    h.x=rand(i+vec2(0.0,0.0));
    h.y=rand(i+vec2(1.0,0.0));
    h.z=rand(i+vec2(0.0,1.0));
    h.w=rand(i+vec2(1.0,1.0));
    return mix(mix(h.x,h.y,f.x),mix(h.z,h.w,f.x),f.y);
}
float noise(in vec2 x,in float t){
    vec2 i=floor(x);
    vec2 f=fract(x);
    vec4 h = vec4(0);
    f=f*f*(f*-2.0+3.0);
    h.x=rand(i+vec2(0.0,0.0),t);
    h.y=rand(i+vec2(1.0,0.0),t);
    h.z=rand(i+vec2(0.0,1.0),t);
    h.w=rand(i+vec2(1.0,1.0),t);
    return mix(mix(h.x,h.y,f.x),mix(h.z,h.w,f.x),f.y);
}
float sdCircle(in vec2 p,in float r){
    return length(p)-r;
}
float sdHexagon(in vec2 p,in float r){
    const vec3 k=vec3(-0.866025404,0.5,0.577350269);
    p=abs(p);
    p-=2.0*min(dot(k.xy,p),0.0)*k.xy;
    p-=vec2(clamp(p.x,-k.z*r,k.z*r),r);
    return length(p)*sign(p.y);
}
float star_burst(in vec2 p,in vec2 center){
    float c0=0.5;
    float c1=2.0;
    float c2=6.0;
    float c3=12.0;
    float c4=2.0;
    float c5=6.2;
    float c6=4.0;
    float c7=0.1;
    float c8=6.2;
    float t=(autop_on>0.5)?xxa*0.35+(acTime*0.5):xxa*0.35;
    float l=length(p);
    float l2=sk_pow(l,c0);
    float n0=noise(vec2(atan(p.y,p.x)*c1,l2)*c2,t);
    float n1=noise(vec2(atan(-p.y,-p.x)*c1,l2)*c2,t);
    float n=sk_pow(max(n0,n1),c3)*sk_pow(saturatef(1.0-l*c4),c5);
    n+=sk_pow(saturatef(1.0-(l*c6-c7)),c8);
    return n;
}
vec3 star_burst3(in vec2 p,in vec2 center){
    p-=center;
    vec3 col = vec3(0);
    col.r=star_burst(p*0.9,center);
    col.g=star_burst(p*1.0,center);
    col.b=star_burst(p*1.1,center);
    return col*vec3(colorlens.r+1.0,colorlens.g+0.5,colorlens.b);
}
float halo(in vec2 p,in vec2 center,in float r,in float offset){
    float c0=0.5;
    float c1=32.0;
    float c2=12.0;
    float c3=2.0;
    float c4=0.7;
    float c5=4.0;
    float c6=5.2;
    float c7=0.5;
    float c8=1.5;
    float c9=0.25;
    float t=dot(center,vec2(c9));
    float l=length(p);
    float l1=abs(l-r);
    float l2=sk_pow(l,c0);
    float n0=noise(vec2(atan(p.y,p.x)*c1,l2)*c2,t);
    float n1=noise(vec2(atan(-p.y,-p.x)*c1,l2)*c2,t);
    float n=mix(sk_pow(max(n0,n1),c3),1.0,c4)*sk_pow(sk_saturate(1.0-l1*c5),c6);
    return n*0.2*saturatef(sk_pow(1.0-saturatef(sk_pow(length(center),c7)),(length(p-center)/r)*c8));
}
vec3 ghost3(in vec2 p,in vec2 center,float focus,in float r,in float offset){
    float shape_factor=0.4;
    p-=center*offset;
    vec2 p2=rotate(p,0.25);
    float d0=mix(sdCircle(p2*0.85,r),sdHexagon(p2*0.85,r),shape_factor);
    float d1=mix(sdCircle(p2,r),sdHexagon(p2,r),shape_factor);
    float d2=mix(sdCircle(p2*1.15,r),sdHexagon(p2*1.15,r),shape_factor);
    return mix(vec3(halo(p*1.05,center,r,offset),halo(p*1.0,center,r,offset),halo(p*0.95,center,r,offset))*vec3(2.0,1.5,1.0),sk_pow(saturatev(1.0-vec3(d0,d1,d2)),vec3(200.0)),focus);
}
void _ac_main(){
    if(1==0){
        _ac_out=_ac_tex(acScreenNorm.st);
    }
    else if(1==1){
        vec4 texColor=_ac_tex(acScreenNorm);
        vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
        vec2 image_size=(acScreenSize);
        vec2 iResolution=vec2(acScreenSize.x,acScreenSize.y);
        vec2 iMouse=vec2(0.5,0.5);
        vec2 TanRyu = vec2(0);
        TanRyu=acScreenNorm;
        TanRyu/=scale;
        TanRyu*=rot2m((0.0+angle)*0.0174533);
        TanRyu+=vec2((250.0+position.x),(-250.0+position.y))*vec2(-1.0,1.0)/500.0;
        vec2 scaleVec = vec2(0);
        scaleVec=vec2(scale*stretch.x,scale*stretch.y);
        TanRyu/=scaleVec;
        vec4 fragColor = vec4(0);
        vec2 p=TanRyu;
        p.x*=iResolution.x/iResolution.y;
        float t0=mod(xxb*1.5,2.0*PI);
        float t1=mod(xxc*0.4,2.0*PI);
        vec2 center=vec2(cos(t0),sin(t0))*0.4*(sin(t1)*0.5+0.5);
        vec3 col=vec3(0.0);
        col+=star_burst3(p,center)*inners;
        if((WITHHALO_on>0.5)){
            col+=ghost3(p,center,0.0,0.15,1.0)*flares;
            col+=ghost3(p,center,0.0,0.5,0.85/1.5)*halos;
        }
        if((SMALLENS_on>0.5)){
            col+=ghost3(p,center,0.3,0.005,0.5/1.5)*vec3(0.5,0.1,-0.05);
            col+=ghost3(p,center,0.3,0.01,0.4/1.5)*vec3(0.0,0.5,-0.05);
        }
        if((BIGLENS_on>0.5)){
            col+=ghost3(p,center,0.2,0.03,-0.8/3.5)*vec3(0.5,0.1,-0.05);
            col+=ghost3(p,center,0.2,0.07,-2.0/3.5)*vec3(0.05,-0.05,0.45);
            col+=ghost3(p,center,0.25,0.04,-3.15/3.5)*vec3(0.0,0.4,0.2);
            col+=ghost3(p,center,0.15,0.085,-3.75/3.5)*vec3(0.0,0.2,0.05);
        }
        col=sk_pow(col,vec3(1.0/2.2));
        float alpbg=blendMode_v==3?0.0:1.0;
        fragColor=vec4(col,alpbg);
        vec4 factor=mix(texColorX,fragColor,1.0);
        vec4 resultfinal = vec4(0);
        if(blendMode_v==0){
            resultfinal=(factor*1.0)*texColor.a;
        }
        else if(blendMode_v==1){
            factor*=1.0;
            vec4 c=factor+vec4(1.0)*(1.0-factor.a);
            resultfinal=vec4((texColor.rgb/texColor.a)*c.rgb,1.0)*texColor.a;
        }
        else if(blendMode_v==2){
            factor*=1.0;
            resultfinal=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-factor.rgb)),1.0)*texColor.a;
        }
        else if(blendMode_v==3){
            factor*=1.0;
            resultfinal=(newLayer(texColor,factor)*1.0)*texColor.a;
        }
        _ac_out=mix(texColor,resultfinal,alpha)*texColor.a;
    }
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
    blendMode_v = _ac_blendMode(blendMode_ix);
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
    WITHHALO_on = p_WITHHALO_on;
    autop_on = p_autop_on;
    position = p_position;
    xxb = p_xxb;
    scale = p_scale;
    xxc = p_xxc;
    SMALLENS_on = p_SMALLENS_on;
    BIGLENS_on = p_BIGLENS_on;
    xxa = p_xxa;
    flares = p_flares;
    halos = p_halos;
    inners = p_inners;
    alpha = p_alpha;
    stretch = vec2(p_stretchX, p_stretchY);
    angle = degrees(p_angle);
    colorlens = p_colorlens;
    blendMode_ix = int(floor(p_blendMode_ix + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
