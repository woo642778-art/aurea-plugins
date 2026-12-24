// Bokeh Parallax - ported to AUREA GLSL from SkSL.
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
float progressa;
float progressb;
float bright;
float alpha;
float angle;
vec4 color1;
vec4 color2;
vec4 color3;
vec4 color4;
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
vec2 acLayerSize = vec2(0);
mat4 acLayerToScreen = mat4(0);
vec4 _ac_fc = vec4(0);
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
const float MATH_PI=float(3.14159265359);
void Rotate(inout vec2 p,float a){
    p=cos(a)*p+sin(a)*vec2(p.y,-p.x);
}
float Circle(vec2 p,float r){
    return (length(p/r)-1.0)*r;
}
float Rand(vec2 c){
    return fract(sin(dot(c.xy,vec2(12.9898,78.233)))*43758.5453);
}
float saturate_(float x){
    return clamp(x,0.0,1.0);
}
void BokehLayer(inout vec3 color,vec2 p,vec3 c){
    float wrap=450.0;
    if(mod(floor(p.y/wrap+0.5),2.0)==0.0){
        p.x+=wrap*0.5;
    }
    vec2 p2=mod(p+0.5*wrap,wrap)-0.5*wrap;
    vec2 cell=floor(p/wrap+0.5);
    float cellR=Rand(cell);
    c*=fract(cellR*3.33+3.33);
    float radius=mix(30.0,70.0,fract(cellR*7.77+7.77));
    p2.x*=mix(0.9,1.1,fract(cellR*11.13+11.13));
    p2.y*=mix(0.9,1.1,fract(cellR*17.17+17.17));
    float sdf=Circle(p2,radius);
    float circle=1.0-sk_smoothstep(0.0,1.0,sdf*0.04);
    float glow=exp(-sdf*0.025)*0.3*(1.0-circle);
    color+=c*(circle+glow);
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec2 TanRyu = vec2(0);
    TanRyu=acScreenNorm;
    TanRyu*=rot2m((0.0+angle)*0.0174533);
    vec4 fragColor = vec4(0);
    vec2 uv=TanRyu;
    vec2 p=(2.0*_ac_fc.xy-TanRyu)/acScreenSize.x*(progressb*100.0);
    vec3 color=mix(vec3(color3.rgb),vec3(color4.rgb),dot(uv,vec2(0.2,0.7)));
    float time_=progressa-15.0;
    Rotate(p,0.2+time_*0.03);
    BokehLayer(color,p+vec2(-50.0*time_+0.0,0.0),3.0*vec3(color1.rgb));
    Rotate(p,0.3-time_*0.05);
    BokehLayer(color,p+vec2(-70.0*time_+33.0,-33.0),3.5*vec3(0.6,0.4,0.2));
    Rotate(p,0.5+time_*0.07);
    BokehLayer(color,p+vec2(-60.0*time_+55.0,55.0),3.0*vec3(0.4,0.3,0.2));
    Rotate(p,0.9-time_*0.03);
    BokehLayer(color,p+vec2(-25.0*time_+77.0,77.0),3.0*vec3(0.4,0.2,0.1));
    Rotate(p,0.0+time_*0.05);
    BokehLayer(color,p+vec2(-15.0*time_+99.0,99.0),3.0*vec3(color2.rgb));
    fragColor=vec4(color,1.0);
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
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    _ac_fc = vec4(_ac_p.x, screen.w - _ac_p.y, 0.5, 1.0);
    vec3 _ac_c = fromLayer * vec3(layer * 0.5, 1.0);
    vec2 _ac_scale = vec2(length(fromLayer[0].xy), length(fromLayer[1].xy));
    acLayerSize = layer * _ac_scale;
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
    progressa = p_progressa;
    progressb = p_progressb;
    bright = p_bright;
    alpha = p_alpha;
    angle = degrees(p_angle);
    color1 = p_color1;
    color2 = p_color2;
    color3 = p_color3;
    color4 = p_color4;
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
