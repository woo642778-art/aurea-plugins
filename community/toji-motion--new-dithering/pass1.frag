// New Dithering - ported to AUREA GLSL from SkSL.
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
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
float SRGB_GAMMA;
float SRGB_INVERSE_GAMMA;
float SRGB_ALPHA;
float alpha;
int blendMode_ix;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }










int blendMode_v = 0;
int _ac_blendMode(int k) { if (k == 0) return 3; if (k == 1) return 0; if (k == 2) return 1; return 2; }
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 acLayerSize = vec2(0);
mat4 acLayerToScreen = mat4(0);
vec4 _ac_fc = vec4(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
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
float linear_to_srgb(float channel){
    if(channel<=0.0031308)return 12.92*channel;
    else return (1.0+SRGB_ALPHA)*sk_pow(channel,1.0/SRGB_GAMMA)-SRGB_ALPHA;
}
float srgb_to_linear(float channel){
    if(channel<=0.04045)return channel/12.92;
    else return sk_pow((channel+SRGB_ALPHA)/(1.0+SRGB_ALPHA),SRGB_INVERSE_GAMMA);
}
vec3 rgb_to_srgb(vec3 rgb){
    return vec3(linear_to_srgb(rgb.r),linear_to_srgb(rgb.g),linear_to_srgb(rgb.b));
}
vec3 srgb_to_rgb(vec3 srgb){
    return vec3(srgb_to_linear(srgb.r),srgb_to_linear(srgb.g),srgb_to_linear(srgb.b));
}
float bayer2(vec2 v){
    v=floor(v);
    return fract(v.y*v.y*0.75+v.x*0.5);
}
float bayer4(vec2 v){
    return bayer2(0.5*v)*0.25+bayer2(v);
}
float bayer8(vec2 v){
    return bayer4(0.5*v)*0.25+bayer2(v);
}
float bayer16(vec2 v){
    return bayer8(0.5*v)*0.25+bayer2(v);
}
float bayer32(vec2 v){
    return bayer16(0.5*v)*0.25+bayer2(v);
}
float bayer64(vec2 v){
    return bayer32(0.5*v)*0.25+bayer2(v);
}
float bayer128(vec2 v){
    return bayer64(0.5*v)*0.25+bayer2(v);
}
void _ac_main(){
    if(1==0){
        _ac_out=_ac_tex(acScreenNorm.st);
    }
    else if(1==1){
        vec4 texColor=_ac_tex(acScreenNorm);
        vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
        vec2 image_size=(acScreenSize);
        vec2 iResolution=vec2(acScreenSize.x,acScreenSize.y);
        vec2 iMouse=vec2(0.5,0.5);
        vec4 fragColor=vec4(0.0);
        vec2 uv=acScreenNorm.st;
        float d=bayer128(_ac_fc.xy)+0.00003051757;
        fragColor.rgb=srgb_to_rgb(_ac_tex(uv).rgb);
        fragColor.rgb=rgb_to_srgb(floor(fragColor.rgb*floor(sk_pow(2.0,1.9)-1.0)+d)/floor(sk_pow(2.0,1.9)-1.0));
        vec4 factor=mix(texColorX,fragColor,1.0);
        float hardness=1.0;
        vec4 resultfinal = vec4(0);
        if(blendMode_v==0){
            resultfinal=(factor*hardness)*texColor.a;
        }
        else if(blendMode_v==1){
            factor*=hardness;
            vec4 c=factor+vec4(1.0)*(1.0-factor.a);
            resultfinal=vec4((texColor.rgb/texColor.a)*c.rgb,1.0)*texColor.a;
        }
        else if(blendMode_v==2){
            factor*=hardness;
            resultfinal=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-factor.rgb)),1.0)*texColor.a;
        }
        else if(blendMode_v==3){
            factor*=hardness;
            resultfinal=(newLayer(texColorX,factor)*hardness)*texColor.a;
        }
        _ac_out=mix(texColor,resultfinal,alpha)*texColor.a;
    }
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    _ac_fc = vec4(_ac_p.x, screen.w - _ac_p.y, 0.5, 1.0);
    vec3 _ac_c = fromLayer * vec3(layer * 0.5, 1.0);
    vec2 _ac_scale = vec2(length(fromLayer[0].xy), length(fromLayer[1].xy));
    acLayerSize = layer * _ac_scale;
    vec2 _ac_o = _ac_layerToNorm(vec2(0.0));
    vec2 _ac_ex = _ac_layerToNorm(vec2(1.0, 0.0)) - _ac_o;
    vec2 _ac_ey = _ac_layerToNorm(vec2(0.0, 1.0)) - _ac_o;
    acLayerToScreen = mat4(_ac_ex.x, _ac_ey.x, 0.0, _ac_o.x, _ac_ex.y, _ac_ey.y, 0.0, _ac_o.y, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0);
    blendMode_v = _ac_blendMode(blendMode_ix);
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    SRGB_GAMMA = p_SRGB_GAMMA;
    SRGB_INVERSE_GAMMA = p_SRGB_INVERSE_GAMMA;
    SRGB_ALPHA = p_SRGB_ALPHA;
    alpha = p_alpha;
    blendMode_ix = int(floor(p_blendMode_ix + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
