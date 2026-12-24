// TanRyu Beast 3D Camera - ported to AUREA GLSL from SkSL.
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
float SPLITXYZ_on;
float ROT2;
float ROT3;
float ROT4;
float fFOV;
float scale;
vec2 position;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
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
void _ac_main(){
    vec2 uv=acLayerNorm-0.5;
    uv*=scale;
    float rx=((SPLITXYZ_on>0.5)?ROT2:0.0)*3.14159265359/180.0;
    float ry=((SPLITXYZ_on>0.5)?ROT3:0.0)*3.14159265359/180.0;
    float rz=((SPLITXYZ_on>0.5)?ROT4:0.0)*3.14159265359/180.0;
    mat3 camMatrix=rotZ(rz)*rotY(ry)*rotX(rx);
    vec3 p3d=vec3(uv,0.0);
    p3d=camMatrix*p3d;
    float persp=1.0/(p3d.z+fFOV);
    vec2 projUV=p3d.xy*persp+0.5;
    vec4 col=vec4(0.0);
    float validX=step(0.0,projUV.x)*step(projUV.x,1.0);
    float validY=step(0.0,projUV.y)*step(projUV.y,1.0);
    float valid=validX*validY;
    if(valid>0.5){
        col=_ac_tex(projUV);
    }
    _ac_out=col;
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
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
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    SPLITXYZ_on = p_SPLITXYZ_on;
    ROT2 = p_ROT2;
    ROT3 = p_ROT3;
    ROT4 = p_ROT4;
    fFOV = p_fFOV;
    scale = p_scale;
    position = vec2(p_positionX, p_positionY);
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
