// 360° Floor Grid - ported to AUREA GLSL from SkSL.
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
vec4 colora;
float position_x;
float position_y;
float position_z;
float progressa;
float progressb;
float angle;
float progressh;
float progressg;
float bright;
float alpha;
float gradient_on;
vec4 color1;
vec4 color2;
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
float derivative(vec2 p){
    vec2 dx=vec2(0,0);
    vec2 dy=vec2(0,0);
    vec2 d=p-floor(p);
    return exp2(-progressh*min((1.0-d.x)*d.x,(1.0-d.y)*d.y)/(dot(dx,dy)+dot(dy,dy)+2e-3));
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec2 TanRyu = vec2(0);
    TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
    TanRyu.y*=acLayerSize.y/acLayerSize.x;
    TanRyu/=(vec3(position_x,position_y,position_z).z/100.0);
    TanRyu*=rot2m((-180.0+angle)*0.0174533);
    TanRyu+=vec2(vec3(position_x,position_y,position_z).x,vec3(position_x,position_y,position_z).y)*vec2(-1.0,1.0)/500.0;
    vec4 result = vec4(0);
    vec3 tot=vec3(0.0);
    float u=progressa*0.2;
    float v=-3.14159265358979*0.6-cos(1.0*0.01)*3.14159265358979*0.1;
    float f=clamp(cos(0.5),0.0,1.0)*progressb;
    vec3 vCamTarget=vec3(0.0,0.2,0.0);
    vec3 vCamPos=vec3(cos(u)*sin(v)*2.0,0.4+f,sin(u)*sin(v));
    vec3 vCamForward=normalize(vCamTarget-vCamPos);
    vec3 vCamRight=normalize(cross(vCamForward,vec3(0.0,1.0,0.0)));
    vec3 vCamUp=normalize(cross(vCamRight,vCamForward));
    for(int m=-1; m<2; m++){
        for(int n=-1; n<2; n++){
            vec2 o=vec2(float(m),float(n))*0.5;
            vec2 s=TanRyu;
            vec3 vRayDir=normalize(s.x*vCamRight+s.y*vCamUp+vCamForward*1.5);
            float d=-vCamPos.y/min(vRayDir.y,-1e-6);
            vec3 vHitPos=vCamPos+vRayDir*d;
            float sV=progressg*derivative(vHitPos.xz*2.0);
            float bV=derivative(vHitPos.xz);
            tot+=mix(vec3(colora.rgb),vec3(1.0-max(bV,sV)),exp2(-0.12*length(vCamPos.xz-vHitPos.xz)));
        }
    }
    tot*=float(1.0/9.0);
    result=vec4(vec3(tot),1.0);
    const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
    vec4 gradmap = vec4(0);
    float luminance=dot(result.rgb,luminanceWeighting);
    gradmap=mix(color1,color2,luminance)*result.a;
    vec4 factor = vec4(0);
    if((gradient_on>0.5)){
        factor=mix(texColorX,gradmap,1.0)*bright;
    }
    else {
        factor=mix(texColorX,result,1.0)*bright;
    }
    vec4 oriTex=mix(texColor,factor,alpha);
    vec4 resultfinal = vec4(0);
    if(blendMode==0){
        resultfinal=oriTex*texColor.a;
    }
    else if(blendMode==1){
        vec4 c=factor+vec4(1.0)*(1.0-factor.a);
        resultfinal=vec4((texColor.rgb/texColor.a)*c.rgb,1.0)*texColor.a;
    }
    else if(blendMode==2){
        resultfinal=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-oriTex.rgb)),1.0)*texColor.a;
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
    colora = p_colora;
    position_x = p_position_x;
    position_y = p_position_y;
    position_z = p_position_z;
    progressa = p_progressa;
    progressb = p_progressb;
    angle = degrees(p_angle);
    progressh = p_progressh;
    progressg = p_progressg;
    bright = p_bright;
    alpha = p_alpha;
    gradient_on = p_gradient_on;
    color1 = p_color1;
    color2 = p_color2;
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
