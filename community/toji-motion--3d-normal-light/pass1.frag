// 3D Normal Light - ported to AUREA GLSL from SkSL.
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
vec2 lightPos;
float height;
float shininess;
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
void _ac_main(){
    vec2 px=1.0/acScreenSize;
    vec4 src=_ac_tex(acScreenNorm);
    vec3 c=src.a>0.0?src.rgb/src.a:src.rgb;
    float l=dot(_ac_tex(acScreenNorm-vec2(px.x,0.0)).rgb,vec3(0.333));
    float r=dot(_ac_tex(acScreenNorm+vec2(px.x,0.0)).rgb,vec3(0.333));
    float u=dot(_ac_tex(acScreenNorm-vec2(0.0,px.y)).rgb,vec3(0.333));
    float dn=dot(_ac_tex(acScreenNorm+vec2(0.0,px.y)).rgb,vec3(0.333));
    vec3 nrm=normalize(vec3((l-r)*height*8.0,(u-dn)*height*8.0,1.0));
    vec2 lp=lightPos/1000.0+0.5;
    vec3 L=normalize(vec3(lp-acScreenNorm,0.6));
    float diff=clamp(dot(nrm,L),0.0,1.0);
    vec3 H=normalize(L+vec3(0.0,0.0,1.0));
    float spec=sk_pow(clamp(dot(nrm,H),0.0,1.0),mix(4.0,64.0,shininess))*shininess;
    _ac_out=vec4(c*(0.4+0.8*diff)+spec,1.0)*src.a;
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
    lightPos = p_lightPos;
    height = p_height;
    shininess = p_shininess;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
