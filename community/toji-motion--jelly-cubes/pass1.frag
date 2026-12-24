// Jelly Cubes - ported to AUREA GLSL from SkSL.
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
float AMOUNT;
float ITER;
float xxa;
float xxp;
float xxq;
float xxr;
float xxs;
float xxe;
float xxf;
float xxg;
float xxm;
float scale;
float angle;
vec4 color1;
vec4 color2;
vec4 color3;
vec4 color4;
vec4 color5;
vec2 position;
vec2 stretch;
float alpha;
float hardness;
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
mat2 rot(float a){
    float c=cos(a);
    float s=sin(a);
    return mat2(c,s,-s,c);
}
float field(vec3 p){
    p.x-=2.0;
    p.y+=sin(p.z*0.2+xxa)*2.0;
    p.y+=cos(p.x*0.2-xxa)*2.0;
    p.z+=xxa;
    p.xz=mod(p.xz+vec2(2.0),4.0)-vec2(2.0);
    vec3 bp=abs(p)-1.0;
    return min(max(max(bp.x,bp.y),bp.z),p.y+0.9);
}
float march(vec3 ro,vec3 rd){
    float t=0.0;
    {
        int i=0;
        for(int _ac_l1=0; _ac_l1<252; _ac_l1++){
            if(_ac_l1>0){
                ++i;
            }
            if(!(i<int(AMOUNT)))break;
            {
                float d=field(ro+rd*t);
                if(d<0.0001||d>200.0)break;
                t+=d*1.0;
            }
        }
    }
    return t;
}
vec3 getNormal(vec3 p){
    vec2 eps=vec2(xxe*sk_pow(length(p),xxf),xxg);
    return normalize(vec3(field(p+eps.xyy)-field(p-eps.xyy),field(p+eps.yxy)-field(p-eps.yxy),field(p+eps.yyx)-field(p-eps.yyx)));
}
float getSss(vec3 ro,vec3 rd){
    float t=0.0;
    {
        float i=0.0;
        for(int _ac_l2=0; _ac_l2<52; _ac_l2++){
            if(_ac_l2>0){
                i+=0.1;
            }
            if(!(i<ITER))break;
            {
                t+=field(ro+rd*i);
            }
        }
    }
    return clamp(exp(t*0.1),0.0,xxm);
}
float getAo(vec3 ro,vec3 rd){
    float t=0.0;
    ro+=rd*0.002;
    int i = 0;
    {
        i=0;
        for(int _ac_l3=0; _ac_l3<1024; _ac_l3++){
            if(_ac_l3>0){
                ++i;
            }
            if(!(i<64))break;
            {
                float d=field(ro+rd*t);
                if(d<0.001||d>100.0)break;
                t+=d;
            }
        }
    }
    return float(i);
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
        TanRyu*=rot2m((-180.0+angle)*0.0174533);
        TanRyu+=vec2((0.0+position.x),(0.0+position.y))*vec2(-1.0,1.0)/500.0;
        vec2 scaleVec = vec2(0);
        scaleVec=vec2(scale*stretch.x,scale*stretch.y);
        TanRyu/=scaleVec;
        vec4 fragColor = vec4(0);
        vec2 uv=TanRyu;
        vec3 cam=vec3(xxp,xxq,xxr);
        vec3 dir=normalize(vec3(uv,-1));
        dir.yz*=rot(xxs);
        cam.z-=xxa*5.0;
        dir.xz*=rot(xxa*0.1);
        float d=march(cam,dir);
        vec3 col=vec3(0.0);
        if(abs(uv.y)<0.85){
            col=vec3(color1.rgb)*uv.y+0.25;
            if(d<100.0){
                vec3 p=cam+dir*d;
                vec3 normal=getNormal(p);
                col+=vec3(color2.rgb)*(sk_pow(1.0-max(0.0,dot(normal,-dir)),0.6));
                col=vec3(1.0)-sk_pow(col,vec3(0.1));
                float ss=getSss(p,dir);
                col+=0.2*vec3(sk_pow(ss,0.5));
                float ao=getAo(p,normal);
                col*=vec3(1.0-ao/428.0);
                col+=0.5*vec3(color3.rgb)*(sk_pow(max(0.0,dot(normal,normalize(vec3(-2.0,2.0,2.0)))),2.0));
                col+=0.5*vec3(color4.rgb)*(sk_pow(max(0.0,dot(normal,normalize(vec3(-2.0,2.0,-2.0)))),2.0));
                col=mix(col,vec3(color5.rgb),d/100.0);
            }
            col=sk_pow(col,vec3(2));
        }
        col*=1.0-length(uv)*0.4;
        fragColor=vec4(sk_pow(col,vec3(1.0/2.2)),1.0);
        vec4 factor=mix(texColorX,fragColor,1.0);
        _ac_out=mix(texColor,factor,alpha)*texColor.a;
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
    AMOUNT = p_AMOUNT;
    ITER = p_ITER;
    xxa = p_xxa;
    xxp = p_xxp;
    xxq = p_xxq;
    xxr = p_xxr;
    xxs = p_xxs;
    xxe = p_xxe;
    xxf = p_xxf;
    xxg = p_xxg;
    xxm = p_xxm;
    scale = p_scale;
    angle = degrees(p_angle);
    color1 = p_color1;
    color2 = p_color2;
    color3 = p_color3;
    color4 = p_color4;
    color5 = p_color5;
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    alpha = p_alpha;
    hardness = p_hardness;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
