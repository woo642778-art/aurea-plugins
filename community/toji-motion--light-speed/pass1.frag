// Light Speed - ported to AUREA GLSL from SkSL.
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
int typeX;
float scalex_on;
float progressa;
float scale;
float progressb;
float progressc;
float invertxy_on;
float angle;
vec2 position;
float bright;
float alpha;
int blendMode;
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
float hash(float f){
    return fract(sin(f*32.34182)*43758.5453);
}
float hash(vec2 p){
    return fract(sin(dot(p.xy,vec2(12.9898,78.233)))*43758.5453);
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec2 TanRyu = vec2(0);
    TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
    TanRyu.y*=acLayerSize.y/acLayerSize.x;
    TanRyu/=(scalex_on>0.5)?(scale+3.0):scale;
    TanRyu*=rot2m((0.0+angle)*0.0174533);
    TanRyu+=vec2((30.0+position.x),(-105.0+position.y))*vec2(-1.0,1.0)/500.0;
    vec2 xnxx=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
    xnxx.y*=acLayerSize.y/acLayerSize.x;
    vec4 fragColor = vec4(0);
    float t=progressa,sgn = 0.0,h = 0.0,h2 = 0.0,h3 = 0.0,band = 0.0,ff = 0.0,df=0.0;
    vec2 s=vec2(acScreenSize.x,acScreenSize.y),uv=TanRyu;
    vec3 dir = vec3(0);
    if(typeX==0){
        dir=-normalize(vec3(-10.0,2.0*t/1000.0,-4.0*t/1000.0));
    }
    else if(typeX==1){
        (invertxy_on>0.5)?dir=-normalize(vec3(-10.0,2.0*sin(t/(101.0-progressc)),5.0*sin(t/(101.0-progressb)))):dir=-normalize(vec3(-10.0,2.0*sin(t/(101.0-progressb)),5.0*sin(t/(101.0-progressc))));
    }
    else if(typeX==2){
        (invertxy_on>0.5)?dir=-normalize(vec3(-10.0,2.0*sin(t/(101.0-progressc)),5.0*tan(t/(101.0-progressb)))):dir=-normalize(vec3(-10.0,2.0*tan(t/(101.0-progressb)),5.0*sin(t/(101.0-progressc))));
    }
    else if(typeX==3){
        (invertxy_on>0.5)?dir=-normalize(vec3(-10.0,2.0*sin(t/(101.0-progressc)),5.0*ceil(t/(101.0-progressb)))):dir=-normalize(vec3(-10.0,2.0*ceil(t/(101.0-progressb)),5.0*sin(t/(101.0-progressc))));
        uv/=0.05;
    }
    vec3 up=vec3(0.0,0.0,1.0);
    vec3 k=vec3(1,2,3)/3.0;
    vec3 col=k-k;
    up=normalize(up-dir*dot(dir,up));
    dir=normalize(dir+=cross(dir,up)*uv.x+s.y/s.x*up*uv.y);
    for(float a=0.0; a<3.14159; a+=1.152){
        df+=0.05;
        dir*=mat3(1.0,1.0,1.0,0.0,cos(a),-sin(a),0.0,sin(a),cos(a));
        vec2 p=dir.zx/max(0.001,abs(dir.y))*vec2(3.0,0.18);
        p.y+=t*12.0+a;
        sgn=sign(dir.y);
        h=hash(floor((p+=0.5+a)*sgn));
        h2=hash(floor(p.y/6.0));
        h3=hash(floor(p.y/20.0*a)+sgn);
        band=abs(p.x)<2.0+floor(30.0*h3*h3)?1.0:0.0;
        ff=h2<0.5?sk_smoothstep(0.6,0.0,length(mod(p,vec2(1.0))-0.5))*6.0:2.0;
        h=h<h2/1.2+0.1?1.0:0.0;
        col+=0.9*mix(k,clamp(abs(fract(h2/5.0+t/30.0+k)*6.0-3.0)-k,0.0,1.0),0.9)*h*band*3.0*ff*sk_pow(abs(dir.y),0.5);
    }
    fragColor.rgb=clamp(col*0.25,0.0,1.0)+df;
    fragColor.a=1.0;
    vec4 factor=mix(texColorX,fragColor,1.0);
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
    _ac_out=mix(texColor,resultfinal,alpha);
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
    typeX = int(floor(p_typeX + 0.5));
    scalex_on = p_scalex_on;
    progressa = p_progressa;
    scale = p_scale;
    progressb = p_progressb;
    progressc = p_progressc;
    invertxy_on = p_invertxy_on;
    angle = degrees(p_angle);
    position = p_position;
    bright = p_bright;
    alpha = p_alpha;
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
