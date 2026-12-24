// Metal Texture+ - ported to AUREA GLSL from SkSL.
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
vec4 sk_i0(vec2 p) { vec4 c = textureLod(getFile(tx_i0), p / vec2(500.0, 249.0), 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 sk_i1(vec2 p) { vec4 c = textureLod(getFile(tx_i1), p / vec2(100.0, 100.0), 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 sk_i2(vec2 p) { vec4 c = textureLod(getFile(tx_i2), p / vec2(420.0, 420.0), 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 screen;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
int texC;
vec2 position;
vec2 stretch;
float scale;
float bright;
float alpha;
float angle;
float grad_on;
vec4 color1;
vec4 color2;
int blendMode;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }



















vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 acLayerSize = vec2(0);
vec2 acLayerCenter = vec2(0);
vec2 acLayerCenterNorm = vec2(0);
vec2 acLayerPivot = vec2(0);
mat4 acLayerToScreen = mat4(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec4 _ac_img_i0(vec2 uv) { return vec4(sk_i0(uv)); }
vec4 _ac_img_i1(vec2 uv) { return vec4(sk_i1(uv)); }
vec4 _ac_img_i2(vec2 uv) { return vec4(sk_i2(uv)); }
vec2 _ac_layerToNorm(vec2 uv) { vec3 a = fromLayer * vec3(vec2(uv.x, 1.0 - uv.y) * layer, 1.0); return _ac_norm(a.xy / a.z - screen.xy); }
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
    vec2 TanRyu = vec2(0);
    TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
    TanRyu.y*=acLayerSize.y/acLayerSize.x;
    TanRyu/=scale;
    TanRyu*=rot2m(angle*0.0174533);
    TanRyu+=position*vec2(-1.0,1.0)/500.0;
    vec2 scaleVec = vec2(0);
    vec2 fragSize=vec2(1.0)/acScreenSize;
    if(acScreenSize.x>acScreenSize.y){
        scaleVec=vec2(scale*(stretch.x+1.0),scale*stretch.y);
    }
    else if(acScreenSize.x<acScreenSize.y){
        scaleVec=vec2(scale*stretch.x,scale*(stretch.y+1.0));
    }
    else {
        scaleVec=vec2(scale*stretch.x,scale*stretch.y);
    }
    TanRyu/=scaleVec;
    vec4 result = vec4(0);
    vec2 uv=TanRyu;
    float g=0.0,l=0.0;
    const float N=16.0;
    for(float i=0.0; i<N; i++){
        g+=sqrt(1.0/N)*(-0.5+_ac_img_i0(uv*vec2(0.06,4.18)+i*vec2((7.0+1.0/N)/256.0)).x);
        l+=sqrt(1.0/N)*(-0.5+_ac_img_i0(vec2(0.0,0.5)+uv*vec2(0.04,0.004)+i*vec2((10.0+1.0/N)/256.0)).x);
    }
    l=exp(4.0*l-1.5);
    g=exp(1.2*g-1.5);
    float v=0.1*g+0.2*l+2.0*g*l;
    vec3 col=vec3(v);
    result=vec4(sk_pow(col,vec3(1.0/2.2)),1.0);
    vec4 factorr = vec4(0);
    if(texC==0){
        factorr=result*texColor.a;
    }
    else if(texC==1){
        TanRyu*=70.0;
        factorr=_ac_img_i1(TanRyu);
    }
    else if(texC==2){
        TanRyu*=3.5;
        factorr=_ac_img_i2(TanRyu);
    }
    const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
    vec4 gradmap = vec4(0);
    float luminance=dot(factorr.rgb,luminanceWeighting);
    gradmap=mix(color1,color2,luminance)*factorr.a;
    vec4 factor=(grad_on>0.5)?mix(texColorX,gradmap,1.0):mix(texColorX,factorr,1.0);
    vec4 resultfinal = vec4(0);
    if(blendMode==0){
        resultfinal=(factor*bright)*texColor.a;
    }
    else if(blendMode==1){
        factor*=bright;
        vec4 c=factor+vec4(1.0)*(1.0-factor.a);
        resultfinal=vec4((texColor.rgb/texColor.a)*c.rgb,1.0)*texColor.a;
    }
    else if(blendMode==2){
        factor*=bright;
        resultfinal=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-factor.rgb)),1.0)*texColor.a;
    }
    _ac_out=mix(texColor,resultfinal,alpha)*texColor.a;
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    vec3 _ac_c = fromLayer * vec3(layer * 0.5, 1.0);
    vec2 _ac_scale = vec2(length(fromLayer[0].xy), length(fromLayer[1].xy));
    acLayerSize = layer * _ac_scale;
    acLayerCenter = _ac_c.xy / _ac_c.z - screen.xy;
    acLayerPivot = acLayerCenter;
    acLayerCenterNorm = _ac_norm(acLayerCenter);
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
    texC = int(floor(p_texC + 0.5));
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    scale = p_scale;
    bright = p_bright;
    alpha = p_alpha;
    angle = degrees(p_angle);
    grad_on = p_grad_on;
    color1 = p_color1;
    color2 = p_color2;
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
