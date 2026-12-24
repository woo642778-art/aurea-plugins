// Smoke Noise - ported to AUREA GLSL from SkSL.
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
vec4 color;
vec2 position;
float lowThreshold;
float progressd;
float thick;
float alpha;
float angle;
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
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec4 newLayer(vec4 a,vec4 b){
    return a*(1.0-b.a)+b;
}
mat2 rot2m(float a){
    float s=sin(a);
    float c=cos(a);
    return mat2(c,-s,s,c);
}
float random(float x){
    return fract(sin(x)*10000.0);
}
float noise(vec2 p){
    return random(p.x+p.y*10000.0);
}
vec2 sw(vec2 p){
    return vec2(floor(p.x),floor(p.y));
}
vec2 se(vec2 p){
    return vec2(ceil(p.x),floor(p.y));
}
vec2 nw(vec2 p){
    return vec2(floor(p.x),ceil(p.y));
}
vec2 ne(vec2 p){
    return vec2(ceil(p.x),ceil(p.y));
}
float smoothNoise(vec2 p){
    vec2 interp=sk_smoothstep(0.0,1.0,fract(p));
    float s=mix(noise(sw(p)),noise(se(p)),interp.x);
    float n=mix(noise(nw(p)),noise(ne(p)),interp.x);
    return mix(s,n,interp.y);
}
float fractalNoise(vec2 p){
    float n=0.0;
    n+=smoothNoise(p);
    n+=smoothNoise(p*2.0)/2.0;
    n+=smoothNoise(p*4.0)/4.0;
    n+=smoothNoise(p*8.0)/8.0;
    n+=smoothNoise(p*16.0)/16.0;
    n/=1.0+1.0/2.0+1.0/4.0+1.0/8.0+1.0/16.0;
    return n;
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 blackTex=vec4(0.0,0.0,0.0,1.0);
    vec2 TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
    TanRyu.y*=acLayerSize.y/acLayerSize.x;
    TanRyu/=1.0;
    TanRyu*=rot2m(angle*0.0174533);
    TanRyu+=vec2((0.0+position.x),(-350.0+position.y))*vec2(-1.0,1.0)/500.0;
    vec4 result = vec4(0);
    vec2 uv=TanRyu;
    vec2 nuv=vec2(uv.x-1.0/6.0,uv.y);
    uv*=vec2(1.0,-1.0);
    float x=fractalNoise(nuv*progressd);
    vec3 final=mix(vec3(x),vec4(0.0,0.0,0.0,1.0).xyz,sk_pow(abs(uv.y),4.0));
    result=vec4(final,1.0)*vec4(color.rgb,1.0);
    vec4 factorr=(result+(result*thick))*alpha;
    vec4 targetLuma=factorr;
    const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
    float luma=dot(targetLuma.rgb,luminanceWeighting);
    float lowThresholdB=(lowThreshold*(1.0+1.0))-0.001;
    float lowThresholdA=lowThresholdB-max(1.0,0.00001);
    float highThresholdA=(1.0*(1.0+1.0)-1.0)+0.001;
    float highThresholdB=highThresholdA+max(1.0,0.00001);
    float lowBlend=sk_smoothstep(lowThresholdA,lowThresholdB,luma);
    float highBlend=1.0-sk_smoothstep(highThresholdA,highThresholdB,luma);
    float lumafx=min(lowBlend,highBlend);
    vec4 factor=targetLuma*lumafx;
    vec4 resultfinal = vec4(0);
    if(blendMode==0){
        factor*=texColor.a;
        resultfinal=newLayer(texColor,factor)*texColor.a;
    }
    else if(blendMode==1){
        vec4 c=factor+vec4(1.0)*(1.0-factor.a);
        resultfinal=vec4((texColor.rgb/texColor.a)*c.rgb,1.0)*texColor.a;
    }
    else if(blendMode==2){
        resultfinal=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-factor.rgb)),1.0)*texColor.a;
    }
    _ac_out=mix(texColor,resultfinal,1.0)*texColor.a;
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
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    color = p_color;
    position = p_position;
    lowThreshold = p_lowThreshold;
    progressd = p_progressd;
    thick = p_thick;
    alpha = p_alpha;
    angle = degrees(p_angle);
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
