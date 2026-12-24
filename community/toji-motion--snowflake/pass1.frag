// Snowflake - ported to AUREA GLSL from SkSL.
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
float autop_on;
float LAYERS;
float EVO;
float DEPTH;
float scale;
vec2 position;
vec2 stretch;
float bright;
float alpha;
float angle;
int blendMode;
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
vec2 p_to_pc(vec2 p){
    return vec2(atan(p.y,p.x),length(p));
}
vec2 pc_to_p(vec2 pc){
    return vec2(pc.y*cos(pc.x),pc.y*sin(pc.x));
}
vec2 fieldA(vec2 pc){
    pc.y+=0.02*floor(cos(pc.x*6.0)*5.0);
    pc.y+=0.01*floor(10.0*cos(pc.x*30.0));
    pc.y+=0.5*cos(pc.y*10.0);
    return pc;
}
vec2 fieldB(vec2 pc,float f){
    pc.y+=0.1*cos(pc.y*100.0+10.0);
    pc.y+=0.1*cos(pc.y*20.0+f);
    pc.y+=0.04*cos(pc.y*10.0+10.0);
    return pc;
}
vec4 snow_flake(vec2 p,float f){
    vec4 col=vec4(0.0);
    vec2 pc=p_to_pc(p*10.0*(8.0-(4.0+DEPTH)));
    pc=fieldA(fieldB(pc,f));
    p=pc_to_p(pc);
    float d=length(p);
    if(d<0.3){
        col.rgba+=vec4(1.0);
    }
    return col;
}
vec4 snow(vec2 p){
    vec4 col=vec4(0.0);
    p.y+=(autop_on>0.5)?2.0*((EVO/2.0)+(acTime*0.5))*0.8:2.0*(EVO/2.0)*0.8;
    p=fract(p+0.5)-0.5;
    p*=1.0;
    p.x+=(autop_on>0.5)?0.01*cos(p.y*3.0+p.x*3.0+((EVO/2.0)+(acTime*0.5))*6.28):0.01*cos(p.y*3.0+p.x*3.0+(EVO/2.0)*6.28);
    if(LAYERS>=1.0){
        col+=snow_flake(p,1.0);
    }
    if(LAYERS>=2.0){
        col+=snow_flake(p+vec2(0.2,-0.1),24.0);
    }
    if(LAYERS>=3.0){
        col+=snow_flake(p*2.0+vec2(-0.4,-0.5),5.0);
    }
    if(LAYERS>=4.0){
        col+=snow_flake(p*1.0+vec2(-0.2,0.4),9.0);
    }
    if(LAYERS>=5.0){
        col+=2.0*snow_flake(p*1.0+vec2(0.4,-0.4),5.0);
    }
    if(LAYERS>=6.0){
        col+=snow_flake(p*1.0+vec2(-1.2,1.2),9.0);
    }
    if(LAYERS>=7.0){
        col+=snow_flake(p*1.0+vec2(2.4,-1.2),5.0);
    }
    if(LAYERS>=8.0){
        col+=snow_flake(p*1.0+vec2(-1.2,1.1),9.0);
    }
    return col*vec4(color1.rgb,0.0);
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec2 image_size=(acScreenSize);
    float maxF=max(acScreenSize.x,acScreenSize.y);
    vec2 texelSize=1.0/vec2(maxF,maxF);
    vec2 TanRyu = vec2(0);
    TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
    TanRyu.y*=acLayerSize.y/acLayerSize.x;
    TanRyu/=scale;
    TanRyu*=rot2m((-180.0+angle)*0.0174533);
    TanRyu+=vec2((0.0+position.x),(0.0+position.y))*vec2(-1.0,1.0)/500.0;
    vec2 scaleVec = vec2(0);
    scaleVec=vec2(scale*stretch.x,scale*stretch.y);
    TanRyu/=scaleVec;
    vec4 fragColor = vec4(0);
    vec2 uv=TanRyu;
    float x=uv.x;
    float y=uv.y;
    vec2 p=vec2(x,y);
    vec4 col=vec4(0.0);
    col+=snow(p*2.0);
    col+=0.8*snow(p*4.0);
    col.a=0.0;
    fragColor=DEPTH<0.001?vec4(0.0):col;
    vec4 factor=mix(texColorX,fragColor,1.0);
    vec4 resultfinal = vec4(0);
    if(blendMode==0){
        resultfinal=(newLayer(texColor,factor)*bright)*texColor.a;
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
    autop_on = p_autop_on;
    LAYERS = p_LAYERS;
    EVO = p_EVO;
    DEPTH = p_DEPTH;
    scale = p_scale;
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    bright = p_bright;
    alpha = p_alpha;
    angle = degrees(p_angle);
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
