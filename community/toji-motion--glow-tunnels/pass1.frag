// Glow Tunnels - ported to AUREA GLSL from SkSL.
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
float autop_on;
float PROGRESS;
float SPEED;
float scale;
float angle;
vec2 position;
vec2 stretch;
float alpha;
float HRD;
int blendMode;
float GRADMAP_on;
vec4 color1;
vec4 color2;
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
vec3 rgb2hsv(vec3 c){
    vec4 K=vec4(0.0,-1.0/3.0,2.0/3.0,-1.0);
    vec4 p=mix(vec4(c.bg,K.wz),vec4(c.gb,K.xy),step(c.b,c.g));
    vec4 q=mix(vec4(p.xyw,c.r),vec4(c.r,p.yzx),step(p.x,c.r));
    float d=q.x-min(q.w,q.y);
    float e=1.0e-10;
    return vec3(abs(q.z+(q.w-q.y)/(6.0*d+e)),d/(q.x+e),q.x);
}
vec3 hsv2rgb_smooth(in vec3 c){
    vec3 rgb=clamp(abs(mod(c.x*6.0+vec3(0.0,4.0,2.0),6.0)-3.0)-1.0,0.0,1.0);
    rgb=rgb*rgb*(3.0-2.0*rgb);
    return c.z*mix(vec3(1.0),rgb,c.y);
}
float tunnel(vec3 p){
    p.z+=(autop_on>0.5)?PROGRESS+(acTime*SPEED):PROGRESS;
    p.xy+=sin(p.z)*0.5+sin(p.xz*12.0)*0.05+sin(p.zy*20.0)*0.025;
    return 1.0-length(p.xy);
}
float map(vec3 p){
    return tunnel(p);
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
        float iTime=(autop_on>0.5)?PROGRESS+(acTime*SPEED):PROGRESS;
        vec2 TanRyu = vec2(0);
        TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
        TanRyu.y*=acLayerSize.y/acLayerSize.x;
        TanRyu/=scale;
        TanRyu*=rot2m((0.0+angle)*0.0174533);
        TanRyu+=vec2((0.0+position.x),(0.0+position.y))*vec2(-1.0,1.0)/500.0;
        vec2 scaleVec = vec2(0);
        scaleVec=vec2(scale*stretch.x,scale*stretch.y);
        TanRyu/=scaleVec;
        vec4 fragColor = vec4(0);
        vec2 uv=TanRyu;
        vec3 cz=normalize(vec3(0,0,1));
        vec3 cx=normalize(cross(cz,vec3(0,1,0)));
        vec3 cy=normalize(cross(cx,cz));
        vec3 z=vec3(cx*uv.x+cy*uv.y+cz*0.15);
        vec3 pos=vec3(0);
        float d=0.0;
        float att=0.0;
        for(int i=0; i<256; ++i){
            d=map(pos);
            if(d<0.0001)break;
            if(d>10000.0)break;
            pos+=z*d;
            att+=0.2/(abs(d)+0.2);
        }
        vec3 color=rgb2hsv(vec3(0.75,0.2,0.10));
        color.r=pos.z*0.01+sin(-iTime*0.05);
        color=hsv2rgb_smooth(color);
        if(d<10000.0){
            color*=0.3+att*0.006;
        }
        color*=1.0-length(uv);
        fragColor=vec4(color,1.0);
        float hardness=HRD;
        vec4 factor=mix(texColorX,fragColor,1.0);
        const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
        float luminance=dot(fragColor.rgb,luminanceWeighting);
        vec4 gradmap=mix(color1,color2,luminance)*fragColor.a;
        if((GRADMAP_on>0.5)){
            hardness+=2.0;
            factor=mix(texColorX,gradmap,1.0);
        }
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
        _ac_out=mix(texColor,resultfinal,alpha)*texColor.a;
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
    autop_on = p_autop_on;
    PROGRESS = p_PROGRESS;
    SPEED = p_SPEED;
    scale = p_scale;
    angle = degrees(p_angle);
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    alpha = p_alpha;
    HRD = p_HRD;
    blendMode = int(floor(p_blendMode + 0.5));
    GRADMAP_on = p_GRADMAP_on;
    color1 = p_color1;
    color2 = p_color2;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
