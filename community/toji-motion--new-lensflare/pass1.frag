// New Lensflare - ported to AUREA GLSL from SkSL.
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
float position_x;
float position_y;
float position_z;
float progressc;
float progressd;
float progresse;
float progressa;
float progressb;
float alpha;
vec4 color1;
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
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }


















vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 acLayerSize = vec2(0);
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
float rnd(vec2 p){
    float f=fract(sin(dot(p,vec2(12.1234,72.8392))*45123.2));
    return f;
}
float rnd(float w){
    float f=fract(sin(w)*1000.0);
    return f;
}
float regShape(vec2 p,int N){
    float f = 0.0;
    float a=atan(p.x,p.y)+0.2;
    float b=6.28319/float(N);
    f=sk_smoothstep(0.5,0.51,cos(floor(0.5+a/b)*b-a)*length(p.xy));
    return f;
}
vec3 circle(vec2 p,float size,float decay,vec3 color,vec3 color2,float dist,vec2 mouse){
    float l=length(p+mouse*(dist*4.0))+size/2.0;
    float l2=length(p+mouse*(dist*4.0))+size/3.0;
    float c=max(00.01-sk_pow(length(p+mouse*dist),size*1.4),0.0)*50.0;
    float c1=max(0.001-sk_pow(l-0.3,1.0/40.0)+sin(l*30.0),0.0)*3.0;
    float c2=max(0.04/sk_pow(length(p-mouse*dist/2.0+0.09)*1.0,1.0),0.0)/20.0;
    float s=max(00.01-sk_pow(regShape(p*5.0+mouse*dist*5.0+0.9,6),1.0),0.0)*5.0;
    color=0.5+0.5*sin(color);
    color=cos(vec3(color1.rgb)*8.0+dist*4.0)*0.5+0.5;
    vec3 f=c*color;
    f+=c1*color;
    f+=c2*color;
    f+=s*color;
    return f-0.01;
}
float sun(vec2 p,vec2 mouse){
    float f = 0.0;
    vec2 sunp=p+mouse;
    float sun=1.0-length(sunp)*0.0;
    return f;
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec2 TanRyu = vec2(0);
    TanRyu=acScreenNorm;
    TanRyu/=(vec3(position_x,position_y,position_z).z/100.0);
    TanRyu+=vec2((230.0+vec3(position_x,position_y,position_z).x),(-130.0+vec3(position_x,position_y,position_z).y))*vec2(-1.0,1.0)/500.0;
    vec4 fragColor = vec4(0);
    vec2 uv=TanRyu;
    uv.x*=acScreenSize.x/acScreenSize.y;
    vec2 mm=uv;
    mm=vec2(sin(progressc/6.0)/1.0,cos(progressd/4.0)/2.0)/2.0;
    vec3 circColor=vec3(0.9,0.2,0.1);
    vec3 circColor2=vec3(0.3,0.1,0.9);
    vec3 color=mix(vec3(color3.rgb)/0.9,vec3(color4.rgb),uv.y)*progressb;
    for(float i=0.0; i<10.0; i++){
        color+=circle(uv,sk_pow(rnd(i*2000.0)*progressa,2.0)+1.41,0.0,circColor+i,circColor2+i,rnd(i*20.0)*3.0+0.2-0.5,mm);
    }
    float a=atan(uv.y-mm.y,uv.x-mm.x);
    float l=max(1.0-length(uv-mm)-0.84,0.0);
    float bright=progresse;
    color+=max(0.1/sk_pow(length(uv-mm)*5.0,5.0),0.0)*abs(sin(a*5.0+cos(a*9.0)))/20.0;
    color+=max(0.1/sk_pow(length(uv-mm)*10.0,1.0/20.0),0.0)+abs(sin(a*3.0+cos(a*9.0)))/8.0*(abs(sin(a*9.0)))/1.0;
    color+=(max(bright/sk_pow(length(uv-mm)*4.0,1.0/2.0),0.0)*4.0)*vec3(0.2,0.21,0.3)*4.0;
    color*=exp(1.0-length(uv-mm))/5.0;
    fragColor=vec4(color,1.0);
    vec4 factor=mix(texColorX,fragColor,alpha);
    vec4 resultfinal = vec4(0);
    if(blendMode==0){
        resultfinal=(factor*1.0)*texColor.a;
    }
    else if(blendMode==1){
        factor*=1.0;
        vec4 c=factor+vec4(1.0)*(1.0-factor.a);
        resultfinal=vec4((texColor.rgb/texColor.a)*c.rgb,1.0)*texColor.a;
    }
    else if(blendMode==2){
        factor*=1.0;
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
    position_x = p_position_x;
    position_y = p_position_y;
    position_z = p_position_z;
    progressc = p_progressc;
    progressd = p_progressd;
    progresse = p_progresse;
    progressa = p_progressa;
    progressb = p_progressb;
    alpha = p_alpha;
    color1 = p_color1;
    color3 = p_color3;
    color4 = p_color4;
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
