// Dithering - ported to AUREA GLSL from SkSL.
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
vec4 sk_i0(vec2 p) { vec4 c = textureLod(getFile(tx_i0), p / vec2(450.0, 203.0), 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 sk_b0(vec2 p) { return textureLod(t0_b0, p / aurea.region.zw, 0.0); }
vec4 screen;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
int type;
float scale;
float amount;
float angle;
float satt;
float exposure;
float gamma;
float brightness;
float contrast;
float highlights;
float shadows;
float offset;
float alpha;
float greyscale_on;
float inv_on;
int blendMode;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 acLayerSize = vec2(0);
mat4 acLayerToScreen = mat4(0);
vec4 _ac_fc = vec4(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec4 _ac_img_i0(vec2 uv) { return vec4(sk_i0(uv)); }
vec4 _ac_tex_b0(vec2 uv) { return vec4(sk_b0(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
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
float greyScale(in vec3 col){
    return dot(col,vec3(0.2126,0.7152,0.0722));
}
mat2 rotate2d(float angle){
    return mat2(cos(angle),-sin(angle),sin(angle),cos(angle));
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec2 image_size=(acScreenSize);
    vec2 iRes=vec2(acScreenSize.x,acScreenSize.y);
    vec2 TanRyu = vec2(0);
    TanRyu=acScreenNorm.st;
    vec4 fragColor = vec4(0);
    vec2 uv=TanRyu;
    vec4 colX=_ac_tex_b0(uv);
    vec4 col=colX;
    if((greyscale_on>0.5))col.rgb=vec3(greyScale(col.rgb));
    if((greyscale_on>0.5))col.rgb=vec3(1.0)-col.rgb;
    uv*=iRes.xy;
    vec2 p=rotate2d(angle)*uv*scale;
    float pattern = 0.0;
    vec3 xnxx = vec3(0);
    if(type==0){
        pattern=sin(p.x)*amount;
        xnxx=col.rgb*10.0*satt-5.0+pattern;
    }
    else if(type==1){
        pattern=sin(p.x)*sin(p.y)*amount;
        xnxx=col.rgb*10.0*satt-5.0+pattern;
    }
    else if(type==2){
        pattern=_ac_img_i0(_ac_fc.xy/4.0*scale).r*amount/5.0;
        xnxx=step(pattern,col.rgb);
    }
    fragColor=vec4(xnxx,1.0);
    vec4 factor=mix(texColorX,fragColor,1.0);
    vec4 resultfinal = vec4(0);
    if(blendMode==0){
        resultfinal=(factor*1.0)*texColor.a;
    }
    else if(blendMode==1){
        factor*=1.0;
        vec4 c=factor+vec4(1.0)*(1.0-factor.a);
        resultfinal=vec4((texColor.rgb/texColor.a)*c.rgb,1.0)*texColor.a;
    }
    else if(blendMode==2){
        factor*=1.0;
        resultfinal=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-factor.rgb)),1.0)*texColor.a;
    }
    _ac_out=mix(texColor,resultfinal,alpha);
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
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    type = int(floor(p_type + 0.5));
    scale = p_scale;
    amount = p_amount;
    angle = degrees(p_angle);
    satt = p_satt;
    exposure = p_exposure;
    gamma = p_gamma;
    brightness = p_brightness;
    contrast = p_contrast;
    highlights = p_highlights;
    shadows = p_shadows;
    offset = p_offset;
    alpha = p_alpha;
    greyscale_on = p_greyscale_on;
    inv_on = p_inv_on;
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
