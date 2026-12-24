// TanRyu Ultimate Starfield 3D - ported to AUREA GLSL from SkSL.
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
float NUM_LAYERS;
float scale;
float angle;
float PROGRESS;
float SPLIT_PROG_on;
float PROGRESS_X;
float PROGRESS_Y;
float PROGRESS_Z;
float enableGlow_on;
float hardness;
float xxg;
float xxh;
vec4 color1;
vec4 color2;
vec4 color3;
vec4 color4;
vec4 color5;
float SPLITXYZ_on;
float ROT2;
float ROT3;
float ROT4;
float autop_on;
float rrr_on;
float autos_on;
float autor_on;
vec2 position;
vec2 stretch;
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
float acTime = 0.0;
vec2 acLayerSize = vec2(0);
vec2 acLayerCenter = vec2(0);
vec2 acLayerCenterNorm = vec2(0);
vec2 acLayerPivot = vec2(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
mat2 rot2m(float a){
    float s=sin(a);
    float c=cos(a);
    return mat2(c,-s,s,c);
}
mat3 rotX(float a){
    float s=sin(a);
    float c=cos(a);
    return mat3(1.0,0.0,0.0,0.0,c,-s,0.0,s,c);
}
mat3 rotY(float a){
    float s=sin(a);
    float c=cos(a);
    return mat3(c,0.0,s,0.0,1.0,0.0,-s,0.0,c);
}
mat3 rotZ(float a){
    float s=sin(a);
    float c=cos(a);
    return mat3(c,-s,0.0,s,c,0.0,0.0,0.0,1.0);
}
float Star(vec2 uv,float a,float sparkle,bool glowOn){
    vec2 av1=abs(uv);
    vec2 av2=abs(uv*rot2m(a));
    float star=max(av1.x*av1.y,av2.x*av2.y);
    star=max(0.0,1.0-star*(glowOn?1e3:3e3));
    float d=length(uv);
    float m=glowOn?min(5.0,1e-2/(d+0.0001)):sk_smoothstep(0.2,0.0,d);
    return m+sk_pow(star,glowOn?4.0:2.0)*sparkle;
}
float Hash21(vec2 p){
    p=fract(p*vec2(123.34,145.54));
    p+=dot(p,p+45.23);
    return fract(p.x*p.y);
}
vec3 getStarColor(float index){
    int idx=int(mod(index*5.0,5.0));
    if(idx==0)return color1.rgb;
    if(idx==1)return color2.rgb;
    if(idx==2)return color3.rgb;
    if(idx==3)return color4.rgb;
    return color5.rgb;
}
vec3 StarLayer(vec2 uv,vec2 progOffset,float t,float sparkle,mat3 camMat,bool glowOn){
    vec2 shiftedUV=uv+progOffset;
    vec2 gv=fract(shiftedUV)-0.5;
    vec2 id=floor(shiftedUV);
    vec3 col=vec3(0.0);
    for(int y=-1; y<=1; y++){
        for(int x=-1; x<=1; x++){
            vec2 offs=vec2(float(x),float(y));
            float n=Hash21(id-offs);
            vec3 N=fract(n*vec3(10.0,100.0,1000.0));
            vec2 p=(N.xy-0.5)*0.7;
            vec3 starPos3D=vec3(gv-p+offs,0.0);
            starPos3D=camMat*starPos3D;
            float brightness=Star(starPos3D.xy,n*6.2831+(t+xxg),sparkle,glowOn);
            vec3 baseCol=getStarColor(n);
            vec3 star=brightness*baseCol*N.z*N.z;
            star*=1.0+sin(((t+xxh)+n)*20.0)*sk_smoothstep(sin(t)*0.5+0.5,1.0,fract(10.0*n));
            float d=length(gv+offs);
            col+=star*sk_smoothstep(1.5,0.8,d);
        }
    }
    return col;
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    if(texColor.a<=0.0001){
        _ac_out=vec4(0.0);
        return;
    }
    vec2 TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
    TanRyu.y*=acLayerSize.y/acLayerSize.x;
    TanRyu/=scale;
    TanRyu*=rot2m((0.0+angle)*0.0174533);
    TanRyu+=vec2((0.0+position.x),(0.0+position.y))*vec2(-1.0,1.0)/500.0;
    TanRyu/=vec2(scale*stretch.x,scale*stretch.y);
    float rx=((SPLITXYZ_on>0.5)?ROT2:0.0)*3.14159265359/180.0;
    float ry=((SPLITXYZ_on>0.5)?ROT3:0.0)*3.14159265359/180.0;
    float rz=((SPLITXYZ_on>0.5)?ROT4:0.0)*3.14159265359/180.0;
    mat3 camMatrix=rotZ(rz)*rotY(ry)*rotX(rx);
    float masterT=(autop_on>0.5)?((rrr_on>0.5)?PROGRESS*0.1-(acTime*0.5):PROGRESS*0.1+(acTime*0.5)):PROGRESS*0.1;
    vec2 progOffset=vec2(0.0);
    float zProgressMod=0.0;
    if((SPLIT_PROG_on>0.5)){
        progOffset=vec2(PROGRESS_X*0.05,PROGRESS_Y*0.05);
        zProgressMod=PROGRESS_Z*0.05;
    }
    float t=masterT+zProgressMod;
    if((autor_on>0.5)){
        TanRyu*=rot2m(-t*0.2);
    }
    vec3 col=vec3(0.0);
    float speed=0.2;
    int maxLayers=int(clamp(NUM_LAYERS,1.0,25.0));
    float stepVal=1.0/float(maxLayers);
    for(int i=0; i<25; i++){
        if(float(i)>=float(maxLayers))break;
        float fi=float(i)*stepVal;
        float lt=(autos_on>0.5)?fract(t*speed+fi):fract(0.5*speed+fi);
        float sc=mix(10.0,0.25,lt);
        float fade=sk_smoothstep(0.0,0.4,lt)*sk_smoothstep(1.0,0.95,lt);
        vec2 sv=TanRyu*sc+fi*134.53;
        col+=StarLayer(sv,progOffset,t,fade,camMatrix,(enableGlow_on>0.5))*fade;
    }
    col*=((enableGlow_on>0.5)?4.0:2.5);
    vec4 fragColor=vec4(col,1.0);
    vec4 factor=mix(vec4(0.0,0.0,0.0,1.0)*texColor.a,fragColor,1.0);
    vec4 resultfinal = vec4(0);
    if(blendMode==0){
        resultfinal=(factor*hardness)*texColor.a;
    }
    else if(blendMode==1){
        factor*=hardness;
        vec4 c=factor+vec4(1.0)*(1.0-factor.a);
        resultfinal=vec4((texColor.rgb/max(texColor.a,0.001))*c.rgb,1.0)*texColor.a;
    }
    else if(blendMode==2){
        factor*=hardness;
        resultfinal=vec4(1.0-((1.0-(texColor.rgb/max(texColor.a,0.001)))*(1.0-factor.rgb)),1.0)*texColor.a;
    }
    else {
        factor*=hardness;
        resultfinal=(factor*hardness)*texColor.a;
    }
    _ac_out=mix(texColor,resultfinal,alpha)*texColor.a;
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
    NUM_LAYERS = p_NUM_LAYERS;
    scale = p_scale;
    angle = degrees(p_angle);
    PROGRESS = p_PROGRESS;
    SPLIT_PROG_on = p_SPLIT_PROG_on;
    PROGRESS_X = p_PROGRESS_X;
    PROGRESS_Y = p_PROGRESS_Y;
    PROGRESS_Z = p_PROGRESS_Z;
    enableGlow_on = p_enableGlow_on;
    hardness = p_hardness;
    xxg = p_xxg;
    xxh = p_xxh;
    color1 = p_color1;
    color2 = p_color2;
    color3 = p_color3;
    color4 = p_color4;
    color5 = p_color5;
    SPLITXYZ_on = p_SPLITXYZ_on;
    ROT2 = p_ROT2;
    ROT3 = p_ROT3;
    ROT4 = p_ROT4;
    autop_on = p_autop_on;
    rrr_on = p_rrr_on;
    autos_on = p_autos_on;
    autor_on = p_autor_on;
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    alpha = p_alpha;
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
