// 3D Sphere - ported to AUREA GLSL from SkSL.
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
float spin;
float tilt;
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
    vec2 p=acScreenNorm*2.0-1.0;
    float asp=acScreenSize.x/acScreenSize.y;
    p.x*=asp;
    float r=length(p);
    if(r>1.0){
        _ac_out=vec4(0.0);
        return;
    }
    vec3 nrm=vec3(p,sqrt(1.0-r*r));
    vec3 rn=mrotX(radians(tilt))*mrotY(radians(spin))*nrm;
    float uu=0.5+atan(rn.x,rn.z)/(2.0*PI);
    float vv=0.5-asin(clamp(rn.y,-1.0,1.0))/PI;
    vec4 col=_ac_tex(vec2(fract(uu),clamp(vv,0.0,1.0)));
    float diff=clamp(dot(normalize(nrm),normalize(vec3(-0.4,0.5,0.8))),0.0,1.0);
    col.rgb*=mix(1.0,0.3+0.7*diff,light);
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
    spin = degrees(p_spin);
    tilt = degrees(p_tilt);
    light = p_light;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
