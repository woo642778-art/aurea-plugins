// Plasma Wave - ported to AUREA GLSL from SkSL.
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
float AMOUNT;
vec2 position;
float progressa;
float scalex;
float bright;
float alpha;
float angle;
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
const float overallSpeed=0.2;
const float gridSmoothWidth=0.015;
const float axisWidth=0.05;
const float majorLineWidth=0.025;
const float minorLineWidth=0.0125;
const float majorLineFrequency=5.0;
const float minorLineFrequency=1.0;
const vec4 gridColor=vec4(0.5);
const float scale=5.0;
const float minLineWidth=0.02;
const float maxLineWidth=0.5;
const float lineSpeed=1.0*overallSpeed;
const float lineAmplitude=1.0;
const float lineFrequency=0.2;
const float warpSpeed=0.2*overallSpeed;
const float warpFrequency=0.5;
const float warpAmplitude=1.0;
const float offsetFrequency=0.5;
const float offsetSpeed=1.33*overallSpeed;
const float minOffsetSpread=0.6;
const float maxOffsetSpread=2.0;
float drawGridLines(float axis){
    return sk_smoothstep((axisWidth)+gridSmoothWidth,(axisWidth),abs((0.0)-((axis))))+sk_smoothstep(((majorLineWidth))+gridSmoothWidth,((majorLineWidth)),abs(((majorLineFrequency)/2.0)-((abs(mod((axis),(majorLineFrequency))-((majorLineFrequency))/2.0)))))+sk_smoothstep(((minorLineWidth))+gridSmoothWidth,((minorLineWidth)),abs(((minorLineFrequency)/2.0)-((abs(mod((axis),(minorLineFrequency))-((minorLineFrequency))/2.0)))));
}
float drawGrid(vec2 space){
    return min(1.0,drawGridLines(space.x)+drawGridLines(space.y));
}
float random(float t){
    return (cos(t)+cos(t*1.3+1.3)+cos(t*1.4+1.4))/3.0;
}
float getPlasmaY(float x,float horizontalFade,float offset){
    return random(x*lineFrequency+progressa*lineSpeed)*horizontalFade*lineAmplitude+offset;
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec2 TanRyu = vec2(0);
    TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
    TanRyu.y*=acLayerSize.y/acLayerSize.x;
    TanRyu/=scalex;
    TanRyu*=rot2m((-175.0+angle)*0.0174533);
    TanRyu+=vec2((0.0+position.x),(0.0+position.y))*vec2(-1.0,1.0)/500.0;
    vec4 fragColor = vec4(0);
    vec2 uv=acScreenNorm;
    vec2 space=TanRyu;
    float horizontalFade=1.0-(cos(uv.x*6.28)*0.5+0.5);
    float verticalFade=1.0-(cos(uv.y*6.28)*0.5+0.5);
    space.y+=random(space.x*warpFrequency+progressa*warpSpeed)*warpAmplitude*(0.5+horizontalFade);
    space.x+=random(space.y*warpFrequency+progressa*warpSpeed+2.0)*warpAmplitude*horizontalFade;
    vec4 lines=vec4(0);
    {
        float l=0.0;
        for(int _ac_l1=0; _ac_l1<32; _ac_l1++){
            if(_ac_l1>0){
                l++;
            }
            if(!(l<AMOUNT))break;
            {
                float normalizedLineIndex=float(l)/float(AMOUNT);
                float offsetTime=progressa*offsetSpeed;
                float offsetPosition=float(l)+space.x*offsetFrequency;
                float rand=random(offsetPosition+offsetTime)*0.5+0.5;
                float halfWidth=mix(minLineWidth,maxLineWidth,rand*horizontalFade)/2.0;
                float offset=random(offsetPosition+offsetTime*(1.0+normalizedLineIndex))*mix(minOffsetSpread,maxOffsetSpread,horizontalFade);
                float linePosition=getPlasmaY(space.x,horizontalFade,offset);
                float line=sk_smoothstep((halfWidth),0.0,abs((linePosition)-((space.y))))/2.0+sk_smoothstep((halfWidth*0.15)+gridSmoothWidth,(halfWidth*0.15),abs((linePosition)-((space.y))));
                float circleX=mod(float(l)+progressa*lineSpeed,25.0)-12.0;
                vec2 circlePosition=vec2(circleX,getPlasmaY(circleX,horizontalFade,offset));
                float circle=sk_smoothstep((0.01)+gridSmoothWidth,(0.01),length((space)-((circlePosition))))*4.0;
                line=line+circle;
                lines+=line*vec4(color1.rgb,1.0)*rand;
            }
        }
    }
    fragColor=vec4(0.0,0.0,0.0,1.0);
    fragColor*=verticalFade;
    fragColor.a=1.0;
    fragColor+=lines;
    vec4 factor=mix(texColorX,fragColor,alpha);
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
    _ac_out=resultfinal;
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
    AMOUNT = p_AMOUNT;
    position = p_position;
    progressa = p_progressa;
    scalex = p_scalex;
    bright = p_bright;
    alpha = p_alpha;
    angle = degrees(p_angle);
    blendMode = int(floor(p_blendMode + 0.5));
    mkOver = int(floor(p_mkOver + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
