// LUT Stealer - ported to AUREA GLSL from SkSL.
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
vec4 sk_i0(vec2 p) { vec4 c = textureLod(getFile(tx_i0), p / vec2(512.0, 512.0), 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 sk_backdrop(vec2 p) { if (!p_backdrop_connected) return vec4(0.0); vec4 c = textureLod(p_backdrop, p / aurea.region.zw, 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 screen;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
float enableLut_on;
float RAW_on;
float lutLevel;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }










vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 acLayerSize = vec2(0);
vec2 acLayerNorm = vec2(0);
mat4 acLayerToScreen = mat4(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec4 _ac_img_i0(vec2 uv) { return vec4(sk_i0(uv)); }
vec4 _ac_tex_backdrop(vec2 uv) { return vec4(sk_backdrop(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec2 _ac_layerToNorm(vec2 uv) { vec3 a = fromLayer * vec3(vec2(uv.x, 1.0 - uv.y) * layer, 1.0); return _ac_norm(a.xy / a.z - screen.xy); }
vec4 newLayer(vec4 a,vec4 b){
    return a*(1.0-b.a)+b;
}
mat2 rot2m(float a){
    float s=sin(a);
    float c=cos(a);
    return mat2(c,-s,s,c);
}
vec2 l2s(vec2 v){
    return (vec4(v,0.0,1.0)*acLayerToScreen).xy;
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec2 image_size=(acScreenSize);
    vec2 iResolution=vec2(acScreenSize.x,acScreenSize.y);
    vec2 iMouse=vec2(0.5,0.5);
    vec2 TanRyu=1.0-acLayerNorm.st;
    vec4 fragColor = vec4(0);
    vec4 textureColor1=_ac_tex_backdrop(acScreenNorm.st);
    vec4 RawText=_ac_img_i0(TanRyu);
    if((RAW_on>0.5)){
        _ac_out=RawText*texColor.a;
        return;
    }
    if(!(enableLut_on>0.5)){
        _ac_out=textureColor1;
        return;
    }
    vec4 textureColor=vec4(textureColor1.rgb*sk_pow(2.0,-0.2),textureColor1.w);
    float blueColor=textureColor.b*63.0;
    vec2 quad1 = vec2(0);
    quad1.y=floor(floor(blueColor)/8.0);
    quad1.x=floor(blueColor)-(quad1.y*8.0);
    vec2 quad2 = vec2(0);
    quad2.y=floor(ceil(blueColor)/8.0);
    quad2.x=ceil(blueColor)-(quad2.y*8.0);
    vec2 texPos1 = vec2(0);
    texPos1.x=(quad1.x*0.125)+0.5/512.0+((0.125-1.0/512.0)*textureColor.r);
    texPos1.y=(quad1.y*0.125)+0.5/512.0+((0.125-1.0/512.0)*textureColor.g);
    texPos1.y=1.0-texPos1.y;
    vec2 texPos2 = vec2(0);
    texPos2.x=(quad2.x*0.125)+0.5/512.0+((0.125-1.0/512.0)*textureColor.r);
    texPos2.y=(quad2.y*0.125)+0.5/512.0+((0.125-1.0/512.0)*textureColor.g);
    texPos2.y=1.0-texPos2.y;
    vec4 newColor1=_ac_tex(texPos1);
    vec4 newColor2=_ac_tex(texPos2);
    vec4 newColor=mix(newColor1,newColor2,fract(blueColor));
    fragColor=mix(textureColor,vec4(newColor.rgb,textureColor.w),lutLevel);
    _ac_out=fragColor*texColor.a;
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
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    enableLut_on = p_enableLut_on;
    RAW_on = p_RAW_on;
    lutLevel = p_lutLevel;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
