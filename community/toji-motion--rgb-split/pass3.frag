// [X] RGB Split+ - ported to AUREA GLSL from SkSL.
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
vec4 sk_b0(vec2 p) { return textureLod(t0_b0, p / aurea.region.zw, 0.0); }
vec4 screen;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
float strengthh;
float strength;
float angle;
int centerChannel;
int mode_ix;
int mode_v = 0;
int _ac_mode(int k) { if (k == 0) return 2; if (k == 1) return 3; if (k == 2) return 0; return 1; }
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 acLayerSize = vec2(0);
vec2 acLayerNorm = vec2(0);
mat4 acLayerToScreen = mat4(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec4 _ac_tex_b0(vec2 uv) { return vec4(sk_b0(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec2 _ac_layerToNorm(vec2 uv) { vec3 a = fromLayer * vec3(vec2(uv.x, 1.0 - uv.y) * layer, 1.0); return _ac_norm(a.xy / a.z - screen.xy); }
const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
void _ac_main(){
    float rad=angle*0.0174533;
    float adjStrength=strengthh/8.0;
    vec2 offset=vec2(cos(rad)*adjStrength,-sin(rad)*adjStrength);
    vec2 sampleLow=(vec4(acLayerNorm-offset,0.0,1.0)*acLayerToScreen).xy;
    vec2 sampleHigh=(vec4(acLayerNorm+offset,0.0,1.0)*acLayerToScreen).xy;
    vec4 colorLow=_ac_tex_b0(sampleLow);
    vec4 colorHigh=_ac_tex_b0(sampleHigh);
    vec4 colorMid=_ac_tex(acScreenNorm);
    vec4 outColor = vec4(0);
    if(centerChannel==0){
        outColor=vec4(colorMid.r,colorLow.g,colorHigh.b,1.0);
    }
    else if(centerChannel==1){
        outColor=vec4(colorLow.r,colorMid.g,colorHigh.b,1.0);
    }
    else {
        outColor=vec4(colorLow.r,colorHigh.g,colorMid.b,1.0);
    }
    if(mode_v==0){
        _ac_out=outColor*colorMid.a;
    }
    else if(mode_v==1){
        vec4 r=vec4(outColor.r,0.0,0.0,outColor.r);
        vec4 g=vec4(0.0,outColor.g,0.0,outColor.g);
        vec4 b=vec4(0.0,0.0,outColor.b,outColor.b);
        vec4 m=(r+g+b)/3.0;
        vec4 c=vec4(0.0,0.0,0.0,0.0);
        vec4 l=vec4(dot(luminanceWeighting*colorMid.rgb,vec3(1.0)));
        c=m+(c*(1.0-m.a));
        c=l+(c*(1.0-l.a));
        _ac_out=c;
    }
    else if(mode_v==2){
        _ac_out=vec4(outColor.rgb,colorMid.a);
    }
    else {
        _ac_out=outColor*((colorLow.a+colorMid.a+colorHigh.a)/3.0);
    }
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    vec3 _ac_c = fromLayer * vec3(layer * 0.5, 1.0);
    vec2 _ac_scale = vec2(length(fromLayer[0].xy), length(fromLayer[1].xy));
    acLayerSize = layer * _ac_scale;
    vec3 _ac_w = toLayer * vec3(coord, 1.0);
    acLayerNorm = (_ac_w.xy / _ac_w.z) / max(layer, vec2(1.0));
    acLayerNorm.y = 1.0 - acLayerNorm.y;
    vec2 _ac_o = _ac_layerToNorm(vec2(0.0));
    vec2 _ac_ex = _ac_layerToNorm(vec2(1.0, 0.0)) - _ac_o;
    vec2 _ac_ey = _ac_layerToNorm(vec2(0.0, 1.0)) - _ac_o;
    acLayerToScreen = mat4(_ac_ex.x, _ac_ey.x, 0.0, _ac_o.x, _ac_ex.y, _ac_ey.y, 0.0, _ac_o.y, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0);
    mode_v = _ac_mode(mode_ix);
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    strengthh = p_strengthh;
    strength = p_strength;
    angle = degrees(p_angle);
    centerChannel = int(floor(p_centerChannel + 0.5));
    mode_ix = int(floor(p_mode_ix + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
