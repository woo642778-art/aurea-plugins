// Sky Clouds - ported to AUREA GLSL from SkSL.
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
vec4 skycolour2;
vec4 skycolour1;
vec4 ccolor;
float PROGRESS;
float scale;
float angle;
float clouddark;
float cloudlight;
float cloudcover;
float cloudalpha;
float skytint;
vec2 position;
vec2 stretch;
float alpha;
float hardness;
int blendMode_ix;
int blendMode_v = 0;
int _ac_blendMode(int k) { if (k == 0) return 0; if (k == 1) return 3; if (k == 2) return 1; return 2; }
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
const mat2 m=mat2(1.6,1.2,-1.2,1.6);
vec2 hash(vec2 p){
    p=vec2(dot(p,vec2(127.1,311.7)),dot(p,vec2(269.5,183.3)));
    return -1.0+2.0*fract(sin(p)*43758.5453123);
}
float noise(in vec2 p){
    const float K1=0.366025404;
    const float K2=0.211324865;
    vec2 i=floor(p+(p.x+p.y)*K1);
    vec2 a=p-i+(i.x+i.y)*K2;
    vec2 o=(a.x>a.y)?vec2(1.0,0.0):vec2(0.0,1.0);
    vec2 b=a-o+K2;
    vec2 c=a-1.0+2.0*K2;
    vec3 h=max(0.5-vec3(dot(a,a),dot(b,b),dot(c,c)),0.0);
    vec3 n=h*h*h*h*vec3(dot(a,hash(i+0.0)),dot(b,hash(i+o)),dot(c,hash(i+1.0)));
    return dot(n,vec3(70.0));
}
float fbm(vec2 n){
    float total=0.0,amplitude=0.1;
    for(int i=0; i<7; i++){
        total+=noise(n)*amplitude;
        n=m*n;
        amplitude*=0.4;
    }
    return total;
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
        TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
        TanRyu.y*=acLayerSize.y/acLayerSize.x;
        TanRyu/=scale;
        TanRyu*=rot2m((0.0+angle)*0.0174533);
        TanRyu+=vec2((0.0+position.x),(0.0+position.y))*vec2(-1.0,1.0)/500.0;
        vec2 scaleVec = vec2(0);
        scaleVec=vec2(scale*stretch.x,scale*stretch.y);
        TanRyu/=scaleVec;
        vec4 fragColor = vec4(0);
        vec2 p=TanRyu;
        vec2 uv=p*vec2(iResolution.x/iResolution.y,1.0);
        float time_=PROGRESS;
        float q=fbm(uv*1.1*0.5);
        float r=0.0;
        uv*=1.1;
        uv-=q-time_;
        float weight=0.8;
        for(int i=0; i<8; i++){
            r+=abs(weight*noise(uv));
            uv=m*uv+time_;
            weight*=0.7;
        }
        float f=0.0;
        uv=p*vec2(iResolution.x/iResolution.y,1.0);
        uv*=1.1;
        uv-=q-time_;
        weight=0.7;
        for(int i=0; i<8; i++){
            f+=weight*noise(uv);
            uv=m*uv+time_;
            weight*=0.6;
        }
        f*=r+f;
        float c=0.0;
        time_=PROGRESS*2.0;
        uv=p*vec2(iResolution.x/iResolution.y,1.0);
        uv*=1.1*2.0;
        uv-=q-time_;
        weight=0.4;
        for(int i=0; i<7; i++){
            c+=weight*noise(uv);
            uv=m*uv+time_;
            weight*=0.6;
        }
        float c1=0.0;
        time_=PROGRESS*3.0;
        uv=p*vec2(iResolution.x/iResolution.y,1.0);
        uv*=1.1*3.0;
        uv-=q-time_;
        weight=0.4;
        for(int i=0; i<7; i++){
            c1+=abs(weight*noise(uv));
            uv=m*uv+time_;
            weight*=0.6;
        }
        c+=c1;
        vec3 skycolour=mix(skycolour2.rgb,skycolour1.rgb,p.y);
        vec3 cloudcolour=vec3(ccolor.r+0.1,ccolor.g+0.1,ccolor.b)*clamp((clouddark+cloudlight*c),0.0,1.0);
        f=cloudcover+cloudalpha*f*r;
        vec3 result=mix(skycolour,clamp(skytint*skycolour+cloudcolour,0.0,1.0),clamp(f+c,0.0,1.0));
        fragColor=vec4(result,skycolour2.a);
        vec4 factor=mix(texColorX,fragColor,1.0);
        vec4 resultfinal = vec4(0);
        if(blendMode_v==0){
            resultfinal=(factor*hardness)*texColor.a;
        }
        else if(blendMode_v==1){
            factor*=hardness;
            vec4 c=factor+vec4(1.0)*(1.0-factor.a);
            resultfinal=vec4((texColor.rgb/texColor.a)*c.rgb,1.0)*texColor.a;
        }
        else if(blendMode_v==2){
            factor*=hardness;
            resultfinal=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-factor.rgb)),1.0)*texColor.a;
        }
        else if(blendMode_v==3){
            factor*=hardness;
            resultfinal=(newLayer(texColor,factor)*hardness)*texColor.a;
        }
        _ac_out=mix(texColor,resultfinal,alpha)*texColor.a;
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
    skycolour2 = p_skycolour2;
    skycolour1 = p_skycolour1;
    ccolor = p_ccolor;
    PROGRESS = p_PROGRESS;
    scale = p_scale;
    angle = degrees(p_angle);
    clouddark = p_clouddark;
    cloudlight = p_cloudlight;
    cloudcover = p_cloudcover;
    cloudalpha = p_cloudalpha;
    skytint = p_skytint;
    position = p_position;
    stretch = p_stretch;
    alpha = p_alpha;
    hardness = p_hardness;
    blendMode_ix = int(floor(p_blendMode_ix + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
