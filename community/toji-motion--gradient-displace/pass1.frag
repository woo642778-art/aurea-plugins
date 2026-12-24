// Gradient Displace - ported to AUREA GLSL from SkSL.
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
vec4 sk_backdrop(vec2 p) { if (!p_backdrop_connected) return vec4(0.0); vec4 c = textureLod(p_backdrop, p / aurea.region.zw, 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 screen;
float strength;
float smoothing;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec4 _ac_tex_backdrop(vec2 uv) { return vec4(sk_backdrop(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
void _ac_main(){
    vec2 st=acScreenNorm;
    vec2 fragSize=vec2(1.0)/(acScreenSize)*(smoothing*24.0);
    vec4 leftColor=_ac_tex(vec2(acScreenNorm.x-fragSize.x,acScreenNorm.y));
    vec4 rightColor=_ac_tex(vec2(acScreenNorm.x+fragSize.x,acScreenNorm.y));
    vec4 topColor=_ac_tex(vec2(acScreenNorm.x,acScreenNorm.y+fragSize.y));
    vec4 bottomColor=_ac_tex(vec2(acScreenNorm.x,acScreenNorm.y-fragSize.y));
    float left=length(leftColor.rgb*luminanceWeighting);
    float right=length(rightColor.rgb*luminanceWeighting);
    float top=length(topColor.rgb*luminanceWeighting);
    float bottom=length(bottomColor.rgb*luminanceWeighting);
    vec2 gradient=normalize(vec2((right-left)/(2.0*fragSize.x),(top-bottom)/(2.0*fragSize.y)));
    float alpha=1.0;
    alpha=min(alpha,leftColor.a);
    alpha=min(alpha,rightColor.a);
    alpha=min(alpha,topColor.a);
    alpha=min(alpha,bottomColor.a);
    _ac_out=_ac_tex_backdrop(st+gradient*strength)*alpha;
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
    strength = p_strength;
    smoothing = p_smoothing;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
