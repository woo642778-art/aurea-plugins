// DNA - ported to AUREA GLSL from SkSL.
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
float time;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
vec4 color1;
vec4 color2;
float autop_on;
float PROGRESS;
float SIN_DENSITY;
float COLOR_DIFFERENCE;
float scale;
float angle;
vec2 position;
vec2 stretch;
float alpha;
float hardness;
int blendMode;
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
float acTime = 0.0;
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
float linearstep(float a,float b,float x){
    return clamp((b-x)/(b-a),0.0,1.0);
}
vec2 circle(vec2 uv,float pixelSize,float sinDna,float cosDna,float _sign){
    float height=_sign*sinDna;
    float depth=abs((_sign*0.5+0.5)-(cosDna*0.25+0.5));
    float size=0.2+depth*0.1;
    float alpha=1.0-sk_smoothstep(size-pixelSize,size+pixelSize,distance(uv,vec2(0.5,height)));
    return vec2(alpha,depth*COLOR_DIFFERENCE+(1.0-COLOR_DIFFERENCE));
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
        vec2 syamjaidtz = vec2(0);
        syamjaidtz=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
        syamjaidtz.y*=acLayerSize.y/acLayerSize.x;
        syamjaidtz/=scale;
        syamjaidtz*=rot2m((0.0+angle)*0.0174533);
        syamjaidtz+=vec2((0.0+position.x),(0.0-position.y))*vec2(-1.0,1.0)/500.0;
        vec2 scaleVec = vec2(0);
        scaleVec=vec2(scale*stretch.x,scale*stretch.y);
        syamjaidtz/=scaleVec;
        vec4 fragColor = vec4(0);
        float TIME=(autop_on>0.5)?PROGRESS+acTime:PROGRESS;
        vec2 uv=syamjaidtz;
        float angle=0.3;
        uv*=mat2(cos(angle+vec4(0,11,33,0)));
        uv.x-=TIME*0.5;
        float pixelSize=10.0/iResolution.y;
        vec2 baseUV=uv;
        uv.x=fract(uv.x);
        float lineIndex=floor(baseUV.x);
        float dnaTimeIndex=lineIndex*SIN_DENSITY+TIME;
        float sinDna=sin(dnaTimeIndex)*2.0;
        float cosDna=cos(dnaTimeIndex)*2.0;
        float lineSDF=abs(uv.x-0.5);
        float line=sk_smoothstep(pixelSize*2.0,0.0,lineSDF);
        float sinCutLineUp=abs(sinDna);
        float sinCutMaskUp=sk_smoothstep(sinCutLineUp+pixelSize,sinCutLineUp-pixelSize,uv.y);
        float sinCutLineDown=-abs(sinDna);
        float sinCutMaskDown=sk_smoothstep(sinCutLineDown-pixelSize,sinCutLineDown+pixelSize,uv.y);
        vec2 circle1=circle(uv,pixelSize,sinDna,cosDna,1.0);
        vec2 circle2=circle(uv,pixelSize,sinDna,cosDna,-1.0);
        float lineGradient=linearstep(sinCutLineUp,sinCutLineDown,uv.y);
        if(sin(lineIndex*SIN_DENSITY+TIME)>0.0)lineGradient=1.0-lineGradient;
        lineGradient=mix(circle1.y,circle2.y,lineGradient);
        float helis=0.0;
        if(circle1.y<circle2.y){
            helis=mix(helis,circle1.y,circle1.x);
            helis=mix(helis,lineGradient,line*sinCutMaskUp*sinCutMaskDown);
            helis=mix(helis,circle2.y,circle2.x);
        }
        else {
            helis=mix(helis,circle2.y,circle2.x);
            helis=mix(helis,lineGradient,line*sinCutMaskUp*sinCutMaskDown);
            helis=mix(helis,circle1.y,circle1.x);
        }
        fragColor=vec4(helis);
        fragColor.rgb*=color2.rgb;
        vec4 factor=newLayer(color1,fragColor);
        vec4 resultfinal = vec4(0);
        if(blendMode==0){
            resultfinal=(factor*hardness)*texColor.a;
        }
        else if(blendMode==1){
            factor*=hardness;
            vec4 c=factor+vec4(1.0)*(1.0-factor.a);
            resultfinal=vec4((texColor.rgb/texColor.a)*c.rgb,1.0)*texColor.a;
        }
        else if(blendMode==2){
            factor*=hardness;
            resultfinal=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-factor.rgb)),1.0)*texColor.a;
        }
        else if(blendMode==3){
            factor*=hardness;
            resultfinal=(newLayer(texColor,factor)*hardness)*texColor.a;
        }
        _ac_out=mix(texColor,resultfinal,alpha);
    }
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    acTime = time;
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
    time = aurea.time.x;
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    color1 = p_color1;
    color2 = p_color2;
    autop_on = p_autop_on;
    PROGRESS = p_PROGRESS;
    SIN_DENSITY = p_SIN_DENSITY;
    COLOR_DIFFERENCE = p_COLOR_DIFFERENCE;
    scale = p_scale;
    angle = degrees(p_angle);
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    alpha = p_alpha;
    hardness = p_hardness;
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
