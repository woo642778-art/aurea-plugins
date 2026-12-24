// Frosted Blur - ported to AUREA GLSL from SkSL.
// Source: Toji Motion and Tanryu, collected by anxyis. Licence: GPL-3.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return textureLod(fb8, p / aurea.region.zw, 0.0); }
vec4 screen;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
int type;
float iter;
float alpha;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 acLayerSize = vec2(0);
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
float random2(in vec2 st){
    return fract(sin(dot(st.xy,vec2(12.9898,78.233)))*43758.5453123);
}
vec2 myPattern(in vec2 uv){
    vec2 uv2=uv;
    if(type==0){
        uv2.x=uv2.x+0.1*(random2(uv));
    }
    else if(type==1){
        uv2.y=uv2.y+0.1*(random2(uv));
    }
    else if(type==2){
        uv2.x=uv2.x+0.1*(random2(uv));
        uv2.y=uv2.y+0.1*(random2(uv));
    }
    return uv2-uv;
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec2 TanRyu = vec2(0);
    TanRyu=acScreenNorm;
    if(type==0){
        TanRyu+=vec2((-25.0),(0.0))*vec2(-1.0,1.0)/500.0;
    }
    else if(type==1){
        TanRyu+=vec2((0.0),(25.0))*vec2(-1.0,1.0)/500.0;
    }
    else if(type==2){
        TanRyu+=vec2((-25.0),(25.0))*vec2(-1.0,1.0)/500.0;
    }
    vec4 fragColor = vec4(0);
    vec2 uv=TanRyu;
    vec2 p=uv;
    for(int i=0; i<10; i++)p-=myPattern(p)*0.1;
    vec3 col=_ac_tex(p).rgb;
    fragColor=vec4(col,1.0);
    _ac_out=mix(texColor,fragColor,alpha)*texColor.a;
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
    type = int(floor(p_type + 0.5));
    iter = p_iter;
    alpha = p_alpha;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = (p_iter >= 9.5) ? sk_main(sk_coord) : textureLod(fb8, uv, 0.0);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
