// Edge Outline - ported to AUREA GLSL from SkSL.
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
vec4 color;
float strength;
float bg;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
void _ac_main(){
    vec2 px=1.0/acScreenSize;
    float tl=dot(_ac_tex(acScreenNorm+vec2(-px.x,-px.y)).rgb,vec3(0.333));
    float t=dot(_ac_tex(acScreenNorm+vec2(0.0,-px.y)).rgb,vec3(0.333));
    float tr=dot(_ac_tex(acScreenNorm+vec2(px.x,-px.y)).rgb,vec3(0.333));
    float l=dot(_ac_tex(acScreenNorm+vec2(-px.x,0.0)).rgb,vec3(0.333));
    float r=dot(_ac_tex(acScreenNorm+vec2(px.x,0.0)).rgb,vec3(0.333));
    float bl=dot(_ac_tex(acScreenNorm+vec2(-px.x,px.y)).rgb,vec3(0.333));
    float bb=dot(_ac_tex(acScreenNorm+vec2(0.0,px.y)).rgb,vec3(0.333));
    float br=dot(_ac_tex(acScreenNorm+vec2(px.x,px.y)).rgb,vec3(0.333));
    float gx=-tl-2.0*l-bl+tr+2.0*r+br;
    float gy=-tl-2.0*t-tr+bl+2.0*bb+br;
    float g=clamp(length(vec2(gx,gy))*strength,0.0,1.0);
    vec4 src=_ac_tex(acScreenNorm);
    vec3 base=(src.a>0.0?src.rgb/src.a:src.rgb)*bg;
    vec3 outc=mix(base,color.rgb,g);
    _ac_out=vec4(outc,1.0)*max(src.a,g);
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
    color = p_color;
    strength = p_strength;
    bg = p_bg;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
