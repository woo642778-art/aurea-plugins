// 3D Flip - ported to AUREA GLSL from SkSL.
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
float angle;
int axis;
float backDark;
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
    float a=radians(angle);
    mat3 R=axis==0?mrotY(a):mrotX(a);
    vec2 ndc=acScreenNorm*2.0-1.0;
    float asp=acScreenSize.x/acScreenSize.y;
    ndc.x*=asp;
    vec3 ro=vec3(0.0,0.0,-2.8),rd=normalize(vec3(ndc,2.8));
    vec3 N=R*vec3(0.0,0.0,1.0),RU=R*vec3(1.0,0.0,0.0),UP=R*vec3(0.0,1.0,0.0);
    float dn=dot(rd,N);
    if(abs(dn)<0.001){
        _ac_out=vec4(0.0);
        return;
    }
    float t=dot(-ro,N)/dn;
    vec3 hit=ro+rd*t;
    vec2 uv=vec2(dot(hit,RU)/asp,dot(hit,UP))*0.5+0.5;
    bool back=cos(a)<0.0;
    if(back)uv.x=1.0-uv.x;
    if(t<0.0||uv.x<0.0||uv.x>1.0||uv.y<0.0||uv.y>1.0){
        _ac_out=vec4(0.0);
        return;
    }
    vec4 col=_ac_tex(uv);
    if(back)col.rgb*=1.0-backDark;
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
    angle = degrees(p_angle);
    axis = int(floor(p_axis + 0.5));
    backDark = p_backDark;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
