// Glitch Offset - ported to AUREA GLSL from SkSL.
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
int type;
float progress;
float glitchAmplitude;
float seed;
float glitchNarrowness;
float glitchBlockiness;
float glitchMinimizer;
float alpha;
float rcolor_on;
float gcolor_on;
float bcolor_on;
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
float rand(vec2 p){
    float t=floor(progress*20.0)/10.0;
    return fract(sin(dot(p,vec2(t*12.9898,t*78.233)))*43758.5453);
}
float noise(vec2 uv,float blockiness){
    vec2 lv=fract(uv);
    vec2 id=floor(uv);
    float n1=rand(id);
    float n2=rand(id+vec2(1,0));
    float n3=rand(id+vec2(0,1));
    float n4=rand(id+vec2(1,1));
    vec2 u=sk_smoothstep(0.0,1.0+blockiness,lv);
    return mix(mix(n1,n2,u.x),mix(n3,n4,u.x),u.y);
}
float fbm(vec2 uv,int count,float blockiness,float complexity){
    float val=0.0;
    float amp=0.5;
    {
        for(int _ac_l1=0; _ac_l1<1024; _ac_l1++){
            if(!(count!=0))break;
            {
                val+=amp*noise(uv,blockiness);
                amp*=0.5;
                uv*=complexity;
                count--;
            }
        }
    }
    return val;
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 result = vec4(0);
    vec2 uv=acScreenNorm;
    float aspect=acScreenSize.x/acScreenSize.y;
    vec2 a=vec2(uv.x*aspect,uv.y);
    vec2 uv2=vec2(a.x/acScreenSize.x,exp(a.y));
    uv2*=rot2m(seed*0.0174533);
    float shift=glitchAmplitude*sk_pow(fbm(uv2,4,glitchBlockiness,glitchNarrowness),glitchMinimizer);
    float colR = 0.0;
    if((rcolor_on>0.5)){
        colR=_ac_tex(vec2(uv.x+shift,uv.y)).r*(1.0-shift);
    }
    else {
        colR=_ac_tex(vec2(uv.x-shift,uv.y)).r*(1.0-shift);
    }
    float colG = 0.0;
    if((gcolor_on>0.5)){
        colG=_ac_tex(vec2(uv.x+shift,uv.y)).g*(1.0-shift);
    }
    else {
        colG=_ac_tex(vec2(uv.x-shift,uv.y)).g*(1.0-shift);
    }
    float colB = 0.0;
    if((bcolor_on>0.5)){
        colB=_ac_tex(vec2(uv.x+shift,uv.y)).b*(1.0-shift);
    }
    else {
        colB=_ac_tex(vec2(uv.x-shift,uv.y)).b*(1.0-shift);
    }
    vec3 f=vec3(colR,colG,colB);
    result=vec4(f,1.0);
    vec4 factor=result*alpha;
    factor*=texColor.a;
    vec4 resultfinal=factor+(texColor*(1.0-factor.a));
    vec4 targetLuma=resultfinal;
    const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
    float luma=dot(targetLuma.rgb,luminanceWeighting);
    float lowThresholdB=(0.005*(1.0+0.0))-0.001;
    float lowThresholdA=lowThresholdB-max(0.0,0.00001);
    float highThresholdA=(1.0*(1.0+0.0)-0.0)+0.001;
    float highThresholdB=highThresholdA+max(0.0,0.00001);
    float lowBlend=sk_smoothstep(lowThresholdA,lowThresholdB,luma);
    float highBlend=1.0-sk_smoothstep(highThresholdA,highThresholdB,luma);
    float lumafx=min(lowBlend,highBlend);
    vec4 fxLuma=targetLuma*lumafx;
    vec4 rfinal = vec4(0);
    if(type==0){
        rfinal=resultfinal*texColor.a;
    }
    else if(type==1){
        rfinal=fxLuma;
    }
    else if(type==2){
        rfinal=newLayer(texColor,fxLuma);
    }
    _ac_out=rfinal;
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
    type = int(floor(p_type + 0.5));
    progress = p_progress;
    glitchAmplitude = p_glitchAmplitude;
    seed = p_seed;
    glitchNarrowness = p_glitchNarrowness;
    glitchBlockiness = p_glitchBlockiness;
    glitchMinimizer = p_glitchMinimizer;
    alpha = p_alpha;
    rcolor_on = p_rcolor_on;
    gcolor_on = p_gcolor_on;
    bcolor_on = p_bcolor_on;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
