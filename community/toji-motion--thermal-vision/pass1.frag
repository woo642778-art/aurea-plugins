// Thermal Vision - ported to AUREA GLSL from SkSL.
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
float contrast;
float offset;
float amount;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec3 heat(float t){
    t=clamp(t,0.0,1.0);
    vec3 c1=vec3(0.0,0.0,0.1),c2=vec3(0.3,0.0,0.6),c3=vec3(0.9,0.1,0.1);
    vec3 c4=vec3(1.0,0.7,0.0),c5=vec3(1.0,1.0,0.8);
    if(t<0.25)return mix(c1,c2,t/0.25);
    if(t<0.5)return mix(c2,c3,(t-0.25)/0.25);
    if(t<0.75)return mix(c3,c4,(t-0.5)/0.25);
    return mix(c4,c5,(t-0.75)/0.25);
}
void _ac_main(){
    vec4 src=_ac_tex(acScreenNorm);
    vec3 c=src.a>0.0?src.rgb/src.a:src.rgb;
    float lum=dot(c,vec3(0.299,0.587,0.114));
    lum=clamp((lum-0.5)*contrast+0.5+offset,0.0,1.0);
    vec3 col=mix(c,heat(lum),amount);
    _ac_out=vec4(col,1.0)*src.a;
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
    contrast = p_contrast;
    offset = p_offset;
    amount = p_amount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
