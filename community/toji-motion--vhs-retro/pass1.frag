// VHS Retro - ported to AUREA GLSL from SkSL.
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
float distort;
float bleed;
float noise;
float scanline;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
float acTime = 0.0;
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
float rand(vec2 c){
    return fract(sin(dot(c,vec2(12.9898,78.233)))*43758.5453);
}
void _ac_main(){
    vec2 uv=acScreenNorm;
    float t=acTime;
    float line=uv.y*acScreenSize.y;
    float wob=sin(uv.y*8.0+t*2.0)*0.002+sin(uv.y*60.0+t*10.0)*0.0008;
    uv.x+=wob*distort*4.0;
    float bl=bleed*0.008;
    float r=_ac_tex(uv+vec2(bl,0.0)).r;
    vec4 g=_ac_tex(uv);
    float b=_ac_tex(uv-vec2(bl,0.0)).b;
    vec4 col=vec4(r,g.g,b,g.a);
    float n=rand(vec2(floor(line),floor(t*30.0)))*noise*0.35;
    col.rgb+=n*col.a;
    float sl=(sin(line*3.14159)*0.5+0.5);
    col.rgb*=1.0-sl*scanline*0.5;
    _ac_out=col;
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
    distort = p_distort;
    bleed = p_bleed;
    noise = p_noise;
    scanline = p_scanline;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
