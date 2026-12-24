// Rainy Dew - ported to AUREA GLSL from SkSL.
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
float xnxx_on;
float progress;
float scaleuv;
float alpha;
float angle;
vec2 position;
vec2 space;
float scalex;
float scaley;
float scalez;
float alpx;
float alpy;
float xxx_on;
float lightfx_on;
float aai;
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
mat2 rot2m(float a){
    float s=sin(a);
    float c=cos(a);
    return mat2(c,-s,s,c);
}
vec2 l2s(vec2 v){
    return (vec4(v,0.0,1.0)*acLayerToScreen).xy;
}
vec3 N13(float p){
    vec3 p3=fract(vec3(p)*vec3(0.1031,0.11369,0.13787));
    p3+=dot(p3,p3.yzx+19.19);
    return fract(vec3((p3.x+p3.y)*p3.z,(p3.x+p3.z)*p3.y,(p3.y+p3.z)*p3.x));
}
vec4 N14(float t){
    return fract(sin(t*vec4(123.0,1024.0,1456.0,264.0))*vec4(6547.0,345.0,8799.0,1564.0));
}
float N(float t){
    return fract(sin(t*12345.564)*7658.76);
}
float Saw(float b,float t){
    return sk_smoothstep((0.0),(b),(t))*sk_smoothstep((1.0),(b),(t));
}
vec2 DropLayer2(vec2 uv,float t){
    vec2 UV=uv;
    uv.y+=t*0.75;
    vec2 a=vec2(space.x,1.0);
    vec2 grid=a*2.0;
    vec2 id=floor(uv*grid);
    float colShift=N(id.x);
    uv.y+=colShift;
    id=floor(uv*grid);
    vec3 n=N13(id.x*35.2+id.y*2376.1);
    vec2 st=fract(uv*grid)-vec2(0.5,0);
    float x=n.x-0.5;
    float y=UV.y*20.0;
    float wiggle=sin(y+sin(y));
    x+=wiggle*(0.5-abs(x))*(n.z-0.5);
    x*=0.7;
    float ti=fract(t+n.z);
    y=(Saw(0.85,ti)-0.5)*0.9+0.5;
    vec2 p=vec2(x,y);
    float d=length((st-p)*a.yx);
    float mainDrop=sk_smoothstep((0.4),(0.0),(d));
    float r=sqrt(sk_smoothstep((1.0),(y),(st.y)));
    float cd=abs(st.x-x);
    float trail=sk_smoothstep((0.23*r),(0.15*r*r),(cd));
    float trailFront=sk_smoothstep((-0.02),(0.02),(st.y-y));
    trail*=trailFront*r*r;
    y=UV.y;
    float trail2=sk_smoothstep((0.2*r),(0.0),(cd));
    float droplets=max(0.0,(sin(y*(1.0-y)*120.0)-st.y))*trail2*trailFront*n.z;
    y=fract(y*space.y)+(st.y-0.5);
    float dd=length(st-vec2(x,y));
    droplets=sk_smoothstep((0.3),(0.0),(dd));
    float m=(mainDrop+droplets*r*trailFront)*alpy;
    return vec2(m,trail);
}
float StaticDrops(vec2 uv,float t){
    uv*=40.0;
    vec2 id=floor(uv);
    uv=fract(uv)-0.5;
    vec3 n=N13(id.x*107.45+id.y*3543.654);
    vec2 p=(n.xy-0.5)*0.7;
    float d=length(uv-p);
    float fade=Saw(0.025,fract(t+n.z));
    float c=(sk_smoothstep((0.3),(0.0),(d))*fract(n.z*10.0)*fade)*alpx;
    return c;
}
vec2 Drops(vec2 uv,float t,float l0,float l1,float l2){
    float s=StaticDrops(uv*scalex,t)*l0;
    vec2 m1=DropLayer2(uv*scaley,t)*l1;
    vec2 m2=DropLayer2(uv*scalez,t)*l2;
    float c=s+m1.x+m2.x;
    c=sk_smoothstep((0.3),(1.0),(c));
    return vec2(c,max(m1.y*l0,m2.y*l1));
}
void _ac_main(){
    if(1==0){
        _ac_out=_ac_tex(acScreenNorm.st);
    }
    else if(1==1){
        vec4 texColor=_ac_tex(acScreenNorm);
        vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
        vec2 TanRyu = vec2(0);
        TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
        TanRyu.y*=acLayerSize.y/acLayerSize.x;
        if(false){
            TanRyu/=(scaleuv+1.5);
        }
        else {
            TanRyu/=scaleuv;
        }
        TanRyu*=rot2m((-180.0+angle)*0.0174533);
        TanRyu+=vec2((0.0+position.x),(0.0+position.y))*vec2(-1.0,1.0)/500.0;
        vec4 fragColor = vec4(0);
        vec2 uv=TanRyu;
        vec2 UV=acScreenNorm;
        vec3 M=vec3(0.0,0.0,0.0);
        float T=progress+M.x*2.0;
        if(false){
            T=mod(progress,102.0);
            T=mix(T,M.x*102.0,M.z>0.0?1.0:0.0);
        }
        float t=T*0.2;
        float rainAmount=0.0>0.0?M.y:sin(T*0.05)*0.3+0.7;
        float maxBlur=mix(3.0,6.0,rainAmount);
        float minBlur=2.0;
        float story=0.0;
        float heart=0.0;
        if(false){
            story=sk_smoothstep((0.0),(70.0),(T));
            t=min(1.0,T/70.0);
            t=1.0-t;
            t=(1.0-t*t)*70.0;
            minBlur=4.0+sk_smoothstep((0.5),(1.0),(story))*3.0;
            maxBlur=6.0+sk_smoothstep((0.5),(1.0),(story))*1.5;
            vec2 hv=uv-vec2(0.0,-0.1);
            hv.x*=0.5;
            float s=sk_smoothstep((110.0),(70.0),(T));
            hv.y-=sqrt(abs(hv.x))*0.5*s;
            heart=length(hv);
            heart=sk_smoothstep((0.4*s),(0.2*s),(heart))*s;
            rainAmount=heart;
            maxBlur-=heart;
            uv*=1.5;
            t*=0.25;
        }
        float staticDrops=sk_smoothstep((-0.5),(1.0),(rainAmount))*2.0;
        float layer1=sk_smoothstep((0.25),(0.75),(rainAmount));
        float layer2=sk_smoothstep((0.0),(0.5),(rainAmount));
        vec2 c=Drops(uv,t,staticDrops,layer1,layer2);
        vec2 e=vec2(0.001,0.0);
        float cx=Drops(uv+e,t,staticDrops,layer1,layer2).x;
        float cy=Drops(uv+e.yx,t,staticDrops,layer1,layer2).x;
        vec2 n=vec2(cx-c.x,cy-c.x);
        if(false){
            n*=1.0-sk_smoothstep((60.0),(85.0),(T));
            c.y*=1.0-sk_smoothstep((80.0),(100.0),(T))*0.8;
        }
        float focus=mix(maxBlur-c.y,minBlur,sk_smoothstep((0.1),(0.2),(c.x)));
        vec4 col=_ac_tex(UV+n);
        if((xxx_on>0.5)){
            col.a*=focus;
        }
        else {
            col.a=focus;
        }
        if((lightfx_on>0.5)){
            t=(T+3.0)*0.5;
            float colFade=(sin(t*0.2)*aai+0.5+story*1.0);
            col.rgb*=(mix(vec3(1.0),vec3(0.8,0.9,1.3),colFade)*1.0);
            float fade=sk_smoothstep((0.0),(10.0),(T));
            float lightning=sin(t*sin(t*10.0));
            lightning*=sk_pow(max(0.0,sin(t+sin(t))),10.0);
            col.rgb*=(1.0+lightning*fade*mix(1.0,0.1,story*story)*0.5);
            col.rgb*=(1.0-dot(UV-=0.5,UV)*1.0);
            if(false){
                col.rgb=(mix(sk_pow(col.rgb,vec3(1.2)),col.rgb,heart)*1.0);
                fade*=sk_smoothstep((102.0),(97.0),(T));
            }
            col.rgb*=fade;
        }
        fragColor=col;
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
    xnxx_on = p_xnxx_on;
    progress = p_progress;
    scaleuv = p_scaleuv;
    alpha = p_alpha;
    angle = degrees(p_angle);
    position = p_position;
    space = p_space;
    scalex = p_scalex;
    scaley = p_scaley;
    scalez = p_scalez;
    alpx = p_alpx;
    alpy = p_alpy;
    xxx_on = p_xxx_on;
    lightfx_on = p_lightfx_on;
    aai = p_aai;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
