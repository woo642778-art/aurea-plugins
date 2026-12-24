// 3D Cube - ported to AUREA GLSL from SkSL.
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
float spinY;
float spinX;
float light;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
const float PI=3.14159265;
mat3 mrotX(float a){
    float s=sin(a),c=cos(a);
    return mat3(1.0,0.0,0.0,0.0,c,-s,0.0,s,c);
}
mat3 mrotY(float a){
    float s=sin(a),c=cos(a);
    return mat3(c,0.0,s,0.0,1.0,0.0,-s,0.0,c);
}
mat3 mrotZ(float a){
    float s=sin(a),c=cos(a);
    return mat3(c,-s,0.0,s,c,0.0,0.0,0.0,1.0);
}
void _ac_main(){
    vec2 ndc=acScreenNorm*2.0-1.0;
    float asp=acScreenSize.x/acScreenSize.y;
    ndc.x*=asp;
    mat3 R=mrotX(radians(spinX))*mrotY(radians(spinY));
    vec3 ro=R*vec3(0.0,0.0,-3.2);
    vec3 rd=R*normalize(vec3(ndc,2.6));
    vec3 m=1.0/rd;
    vec3 b=abs(m);
    vec3 n=m*ro;
    vec3 t1=-n-b;
    vec3 t2=-n+b;
    float tN=max(max(t1.x,t1.y),t1.z);
    float tF=min(min(t2.x,t2.y),t2.z);
    if(tN>tF||tF<0.0){
        _ac_out=vec4(0.0);
        return;
    }
    vec3 hit=ro+rd*tN;
    vec3 an=abs(hit);
    vec2 uv = vec2(0);
    vec3 nrm = vec3(0);
    if(an.x>=an.y&&an.x>=an.z){
        uv=hit.zy*sign(hit.x);
        nrm=vec3(sign(hit.x),0.0,0.0);
    }
    else if(an.y>=an.z){
        uv=hit.xz*sign(hit.y);
        nrm=vec3(0.0,sign(hit.y),0.0);
    }
    else {
        uv=hit.xy*sign(-hit.z);
        nrm=vec3(0.0,0.0,sign(hit.z));
    }
    uv=uv*0.5+0.5;
    vec4 col=_ac_tex(clamp(uv,0.0,1.0));
    float diff=clamp(dot(R*nrm,normalize(vec3(-0.5,0.6,-0.6))),0.0,1.0);
    col.rgb*=mix(1.0,0.35+0.75*diff,light);
    _ac_out=col;
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    spinY = degrees(p_spinY);
    spinX = degrees(p_spinX);
    light = p_light;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
