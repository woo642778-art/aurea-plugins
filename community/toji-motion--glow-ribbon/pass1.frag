// Glow Ribbon+ - ported to AUREA GLSL from SkSL.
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
vec4 colorkey;
float AMOUNT;
float progressa;
float progressb;
float scale;
float luminance;
vec2 position;
vec2 stretch;
float angle;
float alpha;
float hue;
int blendMode;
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
float squared(float value){
    return value*value;
}
float getAmp(float frequency){
    return vec4(0.0,0.0,0.0,1.0).x;
}
float getWeight(float f){
    return (+getAmp(f-2.0)+getAmp(f-1.0)+getAmp(f+2.0)+getAmp(f+1.0)+getAmp(f))/5.0;
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    mat3 rgb2yuv=mat3(0.299,0.587,0.114,-0.14713,-0.28886,0.436,0.615,-0.51499,-0.10001);
    mat3 yuv2rgb=mat3(1.0,0.0,1.13983,1.0,-0.39465,-0.58060,1.0,2.03211,0.0);
    float rad=hue*0.0174533;
    mat3 huemat=mat3(1.0,0.0,0.0,0.0,cos(rad),sin(rad),0.0,-sin(rad),cos(rad));
    vec4 result = vec4(0);
    vec2 uvTrue = vec2(0);
    uvTrue=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
    uvTrue.y*=acLayerSize.y/acLayerSize.x;
    vec2 uv=uvTrue;
    uv/=scale;
    uv+=position*vec2(-1.0,1.0)/500.0;
    uv.x*=acLayerSize.x/acLayerSize.y;
    uv*=rot2m(angle*0.0174533);
    vec2 scaleVec = vec2(0);
    scaleVec=vec2(scale*stretch.x,scale*stretch.y);
    uv/=scaleVec;
    float lineIntensity = 0.0;
    float glowWidth = 0.0;
    vec3 color=vec3(0.0);
    {
        float i=0.0;
        for(int _ac_l1=0; _ac_l1<32; _ac_l1++){
            if(_ac_l1>0){
                i++;
            }
            if(!(i<AMOUNT))break;
            {
                uv.y+=(0.2*sin(uv.x+i/7.0-progressa*0.6));
                float Y=uv.y+getWeight(squared(i)*20.0)*(vec4(0.0,0.0,0.0,1.0).x-0.5);
                lineIntensity=0.4+squared(1.6*abs(mod(uvTrue.x+i/1.3+progressb,2.0)-1.0));
                glowWidth=abs(lineIntensity/(150.0*Y));
                color+=vec3(glowWidth*(luminance+sin(2.0*1.0)),glowWidth*(luminance-sin(0.0*0.6)),glowWidth*(luminance-cos(0.0*1.0)));
            }
        }
    }
    result=vec4(color,1.0);
    result*=1.0;
    vec4 huecolor = vec4(0);
    vec3 rgb=result.rgb;
    float a=result.a;
    vec3 yuv=rgb*rgb2yuv;
    float origSat=min(1.0,length(yuv.yz)*2.5);
    vec2 satUV=yuv.yz*1.0;
    yuv.yz=mix(satUV,yuv.yz,origSat);
    yuv.yz=yuv.yz*0.0;
    rgb=yuv*yuv2rgb;
    huecolor=vec4(rgb,a);
    huecolor.rgb*=colorkey.rgb;
    huecolor.rgb*=huemat;
    vec4 factor=mix(texColor,huecolor,alpha);
    vec4 resultfinal = vec4(0);
    if(blendMode==0){
        factor*=texColor.a;
        resultfinal=factor+(texColor*(1.0-factor.a));
    }
    else if(blendMode==1){
        vec4 c=factor+vec4(1.0)*(1.0-factor.a);
        resultfinal=vec4((texColor.rgb/texColor.a)*c.rgb,1.0)*texColor.a;
    }
    else if(blendMode==2){
        resultfinal=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-factor.rgb)),1.0)*texColor.a;
    }
    _ac_out=resultfinal;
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
    colorkey = p_colorkey;
    AMOUNT = p_AMOUNT;
    progressa = p_progressa;
    progressb = p_progressb;
    scale = p_scale;
    luminance = p_luminance;
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    angle = degrees(p_angle);
    alpha = p_alpha;
    hue = degrees(p_hue);
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
