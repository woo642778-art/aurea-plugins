// Drowned - ported to AUREA GLSL from SkSL.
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
vec4 sk_i0(vec2 p) { vec4 c = textureLod(getFile(tx_i0), p / vec2(420.0, 199.0), 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 screen;
float time;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
float autop_on;
float SPEED;
vec2 position;
float xxx_x;
float xxx_y;
float xxx_z;
vec2 rrr;
float scale;
float angle;
vec2 stretch;
float PROGRESS;
float bgalpha;
float salpha;
float alpha;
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
float acTime = 0.0;
vec2 acLayerSize = vec2(0);
vec2 acLayerCenter = vec2(0);
vec2 acLayerCenterNorm = vec2(0);
vec2 acLayerPivot = vec2(0);
mat4 acLayerToScreen = mat4(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec4 _ac_img_i0(vec2 uv) { return vec4(sk_i0(uv)); }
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
mat3 rotate_x(float fi){
    float cfi=cos(fi);
    float sfi=sin(fi);
    return mat3(1.0,0.0,0.0,0.0,cfi,-sfi,0.0,sfi,cfi);
}
mat3 rotate_y(float fi){
    float cfi=cos(fi);
    float sfi=sin(fi);
    return mat3(cfi,0.0,sfi,0.0,1.0,0.0,-sfi,0.0,cfi);
}
mat3 rotate_z(float fi){
    float cfi=cos(fi);
    float sfi=sin(fi);
    return mat3(cfi,-sfi,0.0,sfi,cfi,0.0,0.0,0.0,1.0);
}
vec4 noise3v(vec2 p){
    return _ac_img_i0(p);
}
vec4 fbm3v(vec2 p){
    vec4 f=vec4(0.0);
    f+=(vec4(0.5000)*noise3v(p));
    p*=vec2(2.01);
    f+=(vec4(0.2500)*noise3v(p));
    p*=vec2(2.02);
    f+=(vec4(0.1250)*noise3v(p));
    p*=vec2(2.03);
    f+=(vec4(0.0625)*noise3v(p));
    p*=vec2(2.04);
    f/=vec4(0.9375);
    return f;
}
float dplane(vec3 pt,vec4 pl){
    return dot(pl.xyz,pt)+pl.w;
}
float map(vec3 pt){
    return dplane(pt,vec4(0.0,1.0,0.0,1.0));
}
float map2(vec3 pt){
    return dplane(pt,vec4(0.0,1.0,0.0,4.0));
}
float march(vec3 ro,vec3 rd){
    float t=0.0;
    float d=0.0;
    vec3 pt=vec3(0.0);
    for(int i=0; i<1000; ++i){
        pt=ro+rd*t;
        d=map(pt);
        if(d<0.001||t+d>=1000.0){
            break;
        }
        t+=d;
    }
    return d<=0.001?t:1000.0;
}
float march2(vec3 ro,vec3 rd){
    float t=0.0;
    float d=0.0;
    vec3 pt=vec3(0.0);
    for(int i=0; i<1000; ++i){
        pt=ro+rd*t;
        d=map2(pt);
        if(d<0.001||t+d>=1000.0){
            break;
        }
        t+=d;
    }
    return d<=0.001?t:1000.0;
}
float fresnel_step(vec3 I,vec3 N,vec3 f){
    return clamp(f.x+f.y*sk_pow(1.0+dot(I,N),f.z),0.0,1.0);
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
        float iTime=acTime;
        vec2 TanRyu = vec2(0);
        TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
        TanRyu.y*=acLayerSize.y/acLayerSize.x;
        TanRyu/=scale;
        TanRyu*=rot2m((-180.0+angle)*0.0174533);
        TanRyu+=vec2((0.0-position.x),(0.0+position.y))*vec2(-1.0,1.0)/500.0;
        vec2 scaleVec = vec2(0);
        scaleVec=vec2(scale*stretch.x,scale*stretch.y);
        TanRyu/=scaleVec;
        vec4 fragColor = vec4(0);
        vec2 UVX=acScreenNorm;
        vec2 uv=TanRyu*tan(radians(60.0)/2.0);
        vec2 mo=3.14159265359*iMouse.xy/iResolution.xy;
        mat3 rt=rotate_y(mo.x*3.14159265359);
        vec3 up=vec3(0.0,(vec3(xxx_x,xxx_y,xxx_z).y*0.01)+2.8,0.0);
        vec3 fw=vec3(0.65,(vec3(xxx_x,xxx_y,xxx_z).z*0.01)+0.1,(vec3(xxx_x,xxx_y,xxx_z).x*0.01)+0.4)*rt;
        vec3 lf=cross(up,fw);
        vec3 ro=-fw*5.0+vec3(0.0,5.0,0.0);
        vec3 rd=normalize(uv.x*lf+uv.y*up+fw);
        float t=march(ro,rd);
        vec4 cm=_ac_tex(UVX)*bgalpha;
        vec3 pt=rd*t+ro;
        vec3 pn=vec3(rrr.x+0.45,0.6,rrr.y);
        float EVO=(autop_on>0.5)?(PROGRESS*3.5)+(iTime*SPEED):PROGRESS*3.5;
        vec3 dv=fbm3v(pt.xz/512.0+EVO/512.0).xyz-0.5;
        pn=normalize(pn+dv*0.2);
        vec3 rfl=reflect(rd,pn);
        rfl.y=1.0-rfl.y;
        float fs=fresnel_step(rd,pn,vec3(0.0,3.0,6.0));
        vec4 c0=_ac_tex(rfl.zx);
        vec4 c1=_ac_tex(UVX)*bgalpha;
        fragColor=mix(mix(c0,c1,1.0-fs),cm,sk_smoothstep(80.0,160.0,t));
        vec4 factor=mix(texColor,fragColor,salpha);
        _ac_out=(factor*alpha)*texColor.a;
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
    time = aurea.time.x;
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    autop_on = p_autop_on;
    SPEED = p_SPEED;
    position = p_position;
    xxx_x = p_xxx_x;
    xxx_y = p_xxx_y;
    xxx_z = p_xxx_z;
    rrr = vec2(p_rrrX, p_rrrY);
    scale = p_scale;
    angle = degrees(p_angle);
    stretch = vec2(p_stretchX, p_stretchY);
    PROGRESS = p_PROGRESS;
    bgalpha = p_bgalpha;
    salpha = p_salpha;
    alpha = p_alpha;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
