// 3D Ball - ported to AUREA GLSL from SkSL.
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
float gloss;
float size_;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }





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
    vec2 p=(acScreenNorm*2.0-1.0);
    float asp=acScreenSize.x/acScreenSize.y;
    p.x*=asp;
    p/=size_;
    float r2=dot(p,p);
    if(r2>1.0){
        _ac_out=vec4(0.0);
        return;
    }
    float z=sqrt(1.0-r2);
    vec3 nrm=vec3(p,z);
    vec3 rn=mrotY(radians(spin))*nrm;
    float uu=0.5+atan(rn.x,rn.z)/(2.0*PI);
    float vv=0.5-asin(clamp(rn.y,-1.0,1.0))/PI;
    vec4 col=_ac_tex(vec2(fract(uu),clamp(vv,0.0,1.0)));
    vec3 L=normalize(vec3(-0.5,0.6,0.8));
    float diff=clamp(dot(nrm,L),0.0,1.0);
    vec3 H=normalize(L+vec3(0.0,0.0,1.0));
    float spec=sk_pow(clamp(dot(nrm,H),0.0,1.0),mix(8.0,80.0,gloss))*gloss;
    float rim=sk_pow(1.0-z,2.5)*0.4;
    _ac_out=vec4(col.rgb*(0.35+0.8*diff)+spec+rim,1.0);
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
    gloss = p_gloss;
    size_ = p_size;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
