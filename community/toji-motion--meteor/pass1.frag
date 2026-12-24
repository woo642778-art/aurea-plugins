// Meteor - ported to AUREA GLSL from SkSL.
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
float xxa;
float xxx;
float xxc;
float scale;
vec2 position;
vec2 stretch;
float bright;
float alpha;
float angle;
vec4 color1;
vec4 color2;
float mirrx_on;
float mirry_on;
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
vec3 spunk(vec2 uv){
    vec3 col=vec3(color1.rgb);
    uv.x+=sin(0.2+uv.y*0.8)*xxa;
    uv.y+=sin(0.2+uv.x*0.8)*xxx;
    uv.x=uv.x*50.0;
    float dx=fract(uv.x);
    uv.x=floor(uv.x);
    float t=(autop_on>0.5)?PROGRESS+(acTime*0.5):PROGRESS*0.5;
    uv.y*=xxc;
    float o=sin(uv.x*215.4);
    float s=cos(uv.x*33.1)*0.3+0.7;
    float trail=mix(95.0,35.0,s);
    float yv=fract(uv.y+t*s+o)*trail;
    yv=1.0/yv;
    yv=sk_smoothstep(0.0,1.0,yv*yv);
    yv=sin(yv*3.14159)*(s*5.0);
    float d2=sin(dx*3.14159);
    yv*=d2*d2;
    col=col*yv;
    return col;
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec2 image_size=(acScreenSize);
    vec2 iRes=vec2(acScreenSize.x,acScreenSize.y);
    float maxF=max(acScreenSize.x,acScreenSize.y);
    vec2 texelSize=1.0/vec2(maxF,maxF);
    vec2 ryu = vec2(0);
    ryu=acScreenNorm;
    vec2 nxnn = vec2(0);
    nxnn=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
    nxnn.y*=acLayerSize.y/acLayerSize.x;
    nxnn/=10.0;
    vec2 TanRyu = vec2(0);
    TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
    TanRyu.y*=acLayerSize.y/acLayerSize.x;
    TanRyu/=scale;
    TanRyu*=rot2m((0.0+angle)*0.0174533);
    TanRyu+=vec2((0.0+position.x),(0.0+position.y))*vec2(-1.0,1.0)/500.0;
    vec2 scaleVec = vec2(0);
    scaleVec=vec2(scale*stretch.x,scale*stretch.y);
    TanRyu/=scaleVec;
    if((mirrx_on>0.5)){
        TanRyu.x=1.0-TanRyu.x;
    }
    if((mirry_on>0.5)){
        TanRyu.y=1.0-TanRyu.y;
    }
    vec4 fragColor = vec4(0);
    float time_=(autop_on>0.5)?PROGRESS+(acTime*0.5):PROGRESS/10.0;
    vec2 resolution=ryu;
    float an=(autop_on>0.5)?sin(PROGRESS+(acTime*0.5)*64564.8):sin(PROGRESS*64564.8);
    vec3 ro=vec3(16.0*cos(an),0.0,16.0*sin(an));
    vec3 ta=vec3(0.0,0.0,0.0);
    vec3 ww=normalize(ta-ro);
    vec3 uu=normalize(cross(ww,vec3(0.0,1.0,0.0)));
    vec3 vv=normalize(cross(uu,ww));
    vec3 tot=vec3(0.0);
    vec2 ppp=TanRyu;
    vec3 bbk=spunk(ppp.xy);
    vec2 p=nxnn;
    vec3 rd=normalize(p.x*uu+p.y*vv+1.5*ww);
    float v=1.0-abs(p.y);
    vec3 col=bbk*v*2.0*3.0;
    col=sqrt(col);
    tot+=col;
    fragColor=vec4(tot,0.0);
    vec4 factor=mix(texColorX,fragColor,1.0);
    vec4 resultfinal = vec4(0);
    if(blendMode==0){
        resultfinal=(newLayer(color2,factor)*bright)*texColor.a;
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
    autop_on = p_autop_on;
    PROGRESS = p_PROGRESS;
    xxa = p_xxa;
    xxx = p_xxx;
    xxc = p_xxc;
    scale = p_scale;
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    bright = p_bright;
    alpha = p_alpha;
    angle = degrees(p_angle);
    color1 = p_color1;
    color2 = p_color2;
    mirrx_on = p_mirrx_on;
    mirry_on = p_mirry_on;
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
