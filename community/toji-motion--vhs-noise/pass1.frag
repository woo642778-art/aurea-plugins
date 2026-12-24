// VHS Noise - ported to AUREA GLSL from SkSL.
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
float progress;
float scale;
vec2 position;
vec2 stretch;
float bright;
float alpha;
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
float hash11(float a){
    return fract(53.156*sin(a*45.45))-0.5;
}
float dispnoise(float a){
    float a1=hash11(floor(a)),a2=hash11(ceil(a));
    return 0.03*mix(a1,a2,sk_pow(fract(a),8.0));
}
float noise(float a){
    float a1=hash11(floor(a)),a2=hash11(ceil(a));
    return mix(a1+0.5,a2+0.5,sk_pow(fract(a),50.0));
}
float hash21(vec2 a){
    return fract(sin(dot(a,vec2(12.9898,78.233))+progress)*43758.5453);
}
float perlin(vec2 a){
    a*=vec2(100.0,500.0);
    float a1=hash21(floor(a));
    float a2=hash21(floor(a)+vec2(1,0));
    float a3=hash21(floor(a)+vec2(0,1));
    float a4=hash21(ceil(a));
    return sk_pow(mix(mix(a1,a2,fract(a.x)),mix(a3,a4,fract(a.x)),fract(a.y)),2.0);
}
vec4 grade(vec4 color){
    color=sk_pow(color,vec4(2.2));
    color*=vec4(1.3,0.7,0.89,1);
    color=sk_pow(color,vec4(0.4));
    return 1.3*color;
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec2 image_size=(acScreenSize);
    float maxF=max(acScreenSize.x,acScreenSize.y);
    vec2 texelSize=1.0/vec2(maxF,maxF);
    vec2 TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
    TanRyu.y*=acLayerSize.y/acLayerSize.x;
    vec2 scaleVec = vec2(0);
    scaleVec=vec2(scale*stretch.x,scale*stretch.y);
    TanRyu/=scaleVec;
    TanRyu+=vec2((-375.0+position.x),((progress*50.0)+position.y))*vec2(-1.0,1.0)/500.0;
    vec4 fragColor = vec4(0);
    vec2 uv=TanRyu;
    float disp=dispnoise(0.7*uv.y+mod(progress,200.0)*0.2);
    uv.x+=disp;
    if(hash11(floor(progress*4.0)/4.0)>0.47)uv.y+=0.5*hash11(floor(progress*8.0)/4.0);
    uv=fract(uv);
    vec4 color=vec4(0,0,0,1);
    color=grade(color);
    if(hash11(uv.y+floor((progress+uv.y)*16.0)/16.0)>0.497)color+=hash11(floor(100.0*(uv.x-progress)))+0.5;
    color=mix(color,vec4(0.3),max(0.0,sin(uv.y*20.0)*perlin(0.3*uv)*0.5));
    fragColor=color;
    if(abs(TanRyu.y)>acScreenSize.y-50.0*noise(5.0*progress+(uv.y>0.5?0.0:10.0)))fragColor=vec4(perlin(uv)+0.5);
    const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
    vec4 gradmap = vec4(0);
    float luminance=dot(fragColor.rgb,luminanceWeighting);
    gradmap=mix(color1,color2,luminance)*fragColor.a;
    vec4 factor=mix(texColorX,gradmap,1.0);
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
    _ac_out=mix(texColor,resultfinal,alpha);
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
    progress = p_progress;
    scale = p_scale;
    position = vec2(p_positionX, p_positionY);
    stretch = vec2(p_stretchX, p_stretchY);
    bright = p_bright;
    alpha = p_alpha;
    color1 = p_color1;
    color2 = p_color2;
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
