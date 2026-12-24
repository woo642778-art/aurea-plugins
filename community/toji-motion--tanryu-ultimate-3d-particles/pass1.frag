// TanRyu Ultimate 3D Particles - ported to AUREA GLSL from SkSL.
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
float autop_on;
float AMOUNT;
float ROT_x;
float ROT_y;
float ROT_z;
float scale;
float PROGRESS;
float SPEED;
vec4 color1;
vec4 color2;
float SPLITXYZ_on;
float ROT2;
float ROT3;
float ROT4;
float fParticleSize;
float fBrightness;
float fDepthFade;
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
float acTime = 0.0;
vec2 acLayerSize = vec2(0);
vec2 acLayerNorm = vec2(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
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
float noise(vec2 p){
    return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);
}
void _ac_main(){
    vec2 uv=acLayerNorm-0.5;
    uv.x*=1080.0/1350.0;
    uv*=scale;
    vec4 baseColor=_ac_tex(acLayerNorm);
    float t=PROGRESS+((autop_on>0.5)?acTime*SPEED:0.0);
    float rx=((SPLITXYZ_on>0.5)?ROT2:vec3(ROT_x,ROT_y,ROT_z).x)*3.14159265359/180.0;
    float ry=((SPLITXYZ_on>0.5)?ROT3:vec3(ROT_x,ROT_y,ROT_z).y)*3.14159265359/180.0;
    float rz=((SPLITXYZ_on>0.5)?ROT4:vec3(ROT_x,ROT_y,ROT_z).z)*3.14159265359/180.0;
    mat3 camMatrix=rotZ(rz)*rotY(ry)*rotX(rx);
    float density=mix(15.0,50.0,AMOUNT/1000.0);
    vec2 st=uv*density;
    vec2 cellID=floor(st);
    vec2 localUV=fract(st)-0.5;
    localUV.x*=1350.0/1080.0;
    float rnd1=noise(cellID+1.2);
    float rnd2=noise(cellID+3.4);
    float zPos=(noise(cellID+5.6)-0.5)*fDepthFade;
    zPos+=sin(t*0.5+rnd1*6.28)*0.2;
    vec3 p3d=vec3((cellID+vec2(rnd1,rnd2))/density-0.5,zPos);
    p3d=camMatrix*p3d;
    float perspective=1.0/(1.0+p3d.z*0.3);
    vec2 projectedCenter=p3d.xy*perspective;
    float dist=length(localUV-projectedCenter);
    float pSize=fParticleSize*perspective*(0.6+0.4*rnd1);
    float particleMask=sk_smoothstep(pSize,0.0,dist);
    particleMask=sk_pow(particleMask,1.4);
    float threshold=1.0-(AMOUNT/1000.0);
    float activeParticle=step(threshold,noise(cellID*7.1));
    vec3 particleCol=mix(color1.rgb,color2.rgb,rnd1);
    vec3 accColor=particleCol*particleMask*fBrightness*activeParticle;
    float maxAlpha=particleMask*activeParticle;
    vec3 finalRGB=baseColor.rgb+accColor;
    float finalAlpha=max(baseColor.a,maxAlpha);
    _ac_out=vec4(finalRGB,finalAlpha);
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acTime = time;
    vec3 _ac_c = fromLayer * vec3(layer * 0.5, 1.0);
    vec2 _ac_scale = vec2(length(fromLayer[0].xy), length(fromLayer[1].xy));
    acLayerSize = layer * _ac_scale;
    vec3 _ac_w = toLayer * vec3(coord, 1.0);
    acLayerNorm = (_ac_w.xy / _ac_w.z) / max(layer, vec2(1.0));
    acLayerNorm.y = 1.0 - acLayerNorm.y;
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
    AMOUNT = p_AMOUNT;
    ROT_x = p_ROT_x;
    ROT_y = p_ROT_y;
    ROT_z = p_ROT_z;
    scale = p_scale;
    PROGRESS = p_PROGRESS;
    SPEED = p_SPEED;
    color1 = p_color1;
    color2 = p_color2;
    SPLITXYZ_on = p_SPLITXYZ_on;
    ROT2 = p_ROT2;
    ROT3 = p_ROT3;
    ROT4 = p_ROT4;
    fParticleSize = p_fParticleSize;
    fBrightness = p_fBrightness;
    fDepthFade = p_fDepthFade;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
