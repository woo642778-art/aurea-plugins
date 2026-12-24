// Audio Visualisation+ - ported to AUREA GLSL from SkSL.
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
vec4 color1;
vec4 color2;
float progressa;
float progressc;
float amp;
vec2 position;
vec2 stretch;
float scale;
float bright;
float alpha;
float angle;
float adaptive_on;
int blendMode;
int mkOver;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }


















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
mat2 rot2m(float a){
    float s=sin(a);
    float c=cos(a);
    return mat2(c,-s,s,c);
}
vec2 l2s(vec2 v){
    return (vec4(v,0.0,1.0)*acLayerToScreen).xy;
}
vec3 lerp_(vec3 x,vec3 y,float value){
    return (x+value*(y-x));
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec2 TanRyu = vec2(0);
    if((adaptive_on>0.5)){
        TanRyu=acScreenNorm;
    }
    else {
        TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
        TanRyu.y*=acLayerSize.y/acLayerSize.x;
    }
    TanRyu/=scale;
    TanRyu*=rot2m(angle*0.0174533);
    TanRyu+=vec2((0.0+position.x),(0.0+position.y))*vec2(-1.0,1.0)/500.0;
    vec2 scaleVec = vec2(0);
    scaleVec=vec2(scale*stretch.x,scale*stretch.y);
    TanRyu/=scaleVec;
    vec4 result = vec4(0);
    vec2 uv=TanRyu;
    uv.y=1.0-uv.y;
    vec2 uvModulo=mod(uv,vec2(0.04,0.05));
    vec2 griddedUV=uv-uvModulo;
    vec2 heightOfBar=vec2(progressa*8.0)/vec2(-2.5,5.0);
    heightOfBar+=vec2(5.0,2.0)*vec2(griddedUV.r*5.0);
    heightOfBar=sin(heightOfBar);
    float centralGradient=griddedUV.r*(1.0-griddedUV.r)*1.8;
    float wavesWithGradient=heightOfBar.g*centralGradient;
    float bothWaysWave=wavesWithGradient+heightOfBar.r*griddedUV.r*0.3+0.4;
    float displacementOverBeat=abs(progressc)+sin(4.0*amp)+1.8;
    displacementOverBeat/=4.0;
    displacementOverBeat=1.0-displacementOverBeat;
    vec2 gridMask=vec2(griddedUV.g+0.01,min(uvModulo.r,uvModulo.g));
    vec2 patternMask=vec2(bothWaysWave+displacementOverBeat,0.01);
    vec2 masksCombined=gridMask-patternMask;
    masksCombined*=999999.0;
    masksCombined=clamp(masksCombined,0.0,1.0);
    vec3 bottomColor=vec3(color1.rgb);
    vec3 topColor=vec3(color2.rgb);
    vec3 color=lerp_(topColor,bottomColor,griddedUV.g);
    result=vec4(color*masksCombined.g*masksCombined.r,1.0);
    vec4 targetLuma=result;
    const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
    float luma=dot(targetLuma.rgb,luminanceWeighting);
    float lowThresholdB=(0.5*(1.0+1.0))-0.001;
    float lowThresholdA=lowThresholdB-max(1.0,0.00001);
    float highThresholdA=(1.0*(1.0+1.0)-1.0)+0.001;
    float highThresholdB=highThresholdA+max(1.0,0.00001);
    float lowBlend=sk_smoothstep(lowThresholdA,lowThresholdB,luma);
    float highBlend=1.0-sk_smoothstep(highThresholdA,highThresholdB,luma);
    float lumafx=min(lowBlend,highBlend);
    vec4 fxLuma=targetLuma*lumafx;
    vec4 factor=mix(texColorX,fxLuma,alpha);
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
vec4 mkOriginal(vec2 coord) {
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


vec4 sk_main(vec2 coord) {
    vec4 g = mkOriginal(coord);
    if (mkOver == 2) return g;
    vec4 s = sk_image(coord);
    vec3 light = g.rgb;
    vec3 rgb = mkOver == 1 ? s.rgb + light : s.rgb + light - s.rgb * light;
    float a = max(s.a, clamp(max(light.r, max(light.g, light.b)), 0.0, 1.0) * g.a);
    return vec4(clamp(rgb, vec3(0.0), vec3(a)), a);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    color1 = p_color1;
    color2 = p_color2;
    progressa = p_progressa;
    progressc = p_progressc;
    amp = p_amp;
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    scale = p_scale;
    bright = p_bright;
    alpha = p_alpha;
    angle = degrees(p_angle);
    adaptive_on = p_adaptive_on;
    blendMode = int(floor(p_blendMode + 0.5));
    mkOver = int(floor(p_mkOver + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
