// Cosmic Starfield - ported to AUREA GLSL from SkSL.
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
vec4 COL;
float NUM_LAYERS;
float PROGRESS;
float scale;
float angle;
float xxg;
float xxh;
float autop_on;
float rrr_on;
float autos_on;
float autor_on;
float BURST_on;
float xxa;
float xxb;
vec4 COLB;
vec2 position;
vec2 stretch;
float alpha;
float hardness;
int blendMode_ix;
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


























int blendMode_v = 0;
int _ac_blendMode(int k) { if (k == 0) return 0; if (k == 1) return 3; if (k == 2) return 1; return 2; }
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
mat2 Rot(float a){
    float s=sin(a),c=cos(a);
    return mat2(c,-s,s,c);
}
float Star(vec2 uv,float a,float sparkle){
    vec2 av1=abs(uv);
    vec2 av2=abs(uv*Rot(a));
    vec2 av=min(av1,av2);
    vec3 col=vec3(0);
    float d=length(uv);
    float star=av1.x*av1.y;
    star=max(av1.x*av1.y,av2.x*av2.y);
    star=max(0.0,1.0-star*1e3);
    float m=min(5.0,1e-2/d);
    return m+sk_pow(star,4.0)*sparkle;
}
float Hash21(vec2 p){
    p=fract(p*vec2(123.34,145.54));
    p+=dot(p,p+45.23);
    return fract(p.x*p.y);
}
vec3 StarLayer(vec2 uv,float t,float sparkle){
    vec2 gv=fract(uv)-0.5;
    vec2 id=floor(uv);
    vec3 col=vec3(0);
    if((BURST_on>0.5)){
        t=0.0;
    }
    for(int y=-1; y<=1; y++){
        for(int x=-1; x<=1; x++){
            vec2 offs=vec2(x,y);
            float n=Hash21(id-offs);
            vec3 N=fract(n*vec3(10,100,1000));
            vec2 p=(N.xy-0.5)*0.7;
            float brightness=Star(gv-p+offs,n*6.2831+(t+xxg),sparkle);
            vec3 star=brightness*vec3(COL.r+p.x,COL.g,COL.g+p.y)*N.z*N.z;
            star*=1.0+sin(((t+xxh)+n)*20.0)*sk_smoothstep(sin(t)*0.5+0.5,1.0,fract(10.0*n));
            float d=length(gv+offs);
            col+=star*sk_smoothstep(1.5,0.8,d);
        }
    }
    return col;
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
        vec2 uv=TanRyu;
        vec2 M=iMouse.xy/iResolution;
        M*=10.0;
        float t=(autop_on>0.5)?((rrr_on>0.5)?PROGRESS*0.3-(acTime*0.5):PROGRESS*0.3+(acTime*0.5)):PROGRESS*0.3;
        float twirl=sin(t*0.1);
        twirl*=twirl*twirl*sin(dot(uv,uv));
        if((autor_on>0.5)){
            uv*=Rot(-t*0.2);
        }
        vec3 col=vec3(0);
        float speed=-0.2;
        float burst=sin(xxa*0.05);
        float bla=sin(t+sin(t+sin(t)*0.5))*0.5+xxb;
        float d=dot(uv,uv);
        float a=atan(uv.x,uv.y);
        if((BURST_on>0.5)){
            speed=0.1;
            uv/=d;
            uv*=burst+0.2;
        }
        float stp=1.0/NUM_LAYERS;
        {
            float i=0.0;
            for(int _ac_l1=0; _ac_l1<1024; _ac_l1++){
                if(_ac_l1>0){
                    i+=stp;
                }
                if(!(i<1.0))break;
                {
                    float lt=(autos_on>0.5)?fract(t*speed+i):fract(0.5*speed+i);
                    float scale=mix(10.0,0.25,lt);
                    float fade=sk_smoothstep(0.0,0.4,lt)*sk_smoothstep(1.0,0.95,lt);
                    vec2 sv=uv*scale+i*134.53-M;
                    col+=StarLayer(sv,t,fade)*fade;
                }
            }
        }
        if((BURST_on>0.5)){
            float burstFade=sk_smoothstep(0.0,0.02,abs(burst));
            float size=0.9*sin(t)+1.0;
            size=max(size,sqrt(size));
            float fade=size/d;
            col*=mix(1.0,fade,burstFade);
            col+=fade*0.2*vec3(COLB.rgb)*bla*burstFade;
            t*=1.5;
            a-=M.x*0.1;
            float rays=sin(a*5.0+t*3.0)-cos(a*7.0-t);
            rays*=sin(a+t+sin(a*4.0)*10.0)*0.5+0.5;
            col+=rays*bla*0.1*burstFade;
            col+=1.0-burstFade;
        }
        else {
            col*=4.0;
        }
        fragColor=vec4(col,1.0);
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
    COL = p_COL;
    NUM_LAYERS = p_NUM_LAYERS;
    PROGRESS = p_PROGRESS;
    scale = p_scale;
    angle = degrees(p_angle);
    xxg = p_xxg;
    xxh = p_xxh;
    autop_on = p_autop_on;
    rrr_on = p_rrr_on;
    autos_on = p_autos_on;
    autor_on = p_autor_on;
    BURST_on = p_BURST_on;
    xxa = p_xxa;
    xxb = p_xxb;
    COLB = p_COLB;
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    alpha = p_alpha;
    hardness = p_hardness;
    blendMode_ix = int(floor(p_blendMode_ix + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
