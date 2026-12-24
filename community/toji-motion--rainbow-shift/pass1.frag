// Rainbow Shift - ported to AUREA GLSL from SkSL.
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
float speed;
float spread;
float saturation;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
float acTime = 0.0;
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec3 hue(vec3 c,float h){
    mat3 m1=mat3(0.299,0.587,0.114,-0.14713,-0.28886,0.436,0.615,-0.51499,-0.10001);
    mat3 m2=mat3(1.0,0.0,1.13983,1.0,-0.39465,-0.5806,1.0,2.03211,0.0);
    mat3 hm=mat3(1.0,0.0,0.0,0.0,cos(h),sin(h),0.0,-sin(h),cos(h));
    vec3 yuv=c*m1;
    yuv=yuv*hm;
    return yuv*m2;
}
void _ac_main(){
    vec4 src=_ac_tex(acScreenNorm);
    vec3 c=src.a>0.0?src.rgb/src.a:src.rgb;
    float h=acTime*speed*3.14159+(acScreenNorm.x+acScreenNorm.y)*spread*3.14159;
    vec3 shifted=hue(c,h);
    float lum=dot(shifted,vec3(0.299,0.587,0.114));
    shifted=mix(vec3(lum),shifted,saturation);
    _ac_out=vec4(clamp(shifted,0.0,1.0),1.0)*src.a;
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    acTime = time;
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    time = aurea.time.x;
    speed = p_speed;
    spread = p_spread;
    saturation = p_saturation;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
