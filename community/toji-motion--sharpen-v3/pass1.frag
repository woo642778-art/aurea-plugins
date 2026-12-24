// Sharpen V3 - ported to AUREA GLSL from SkSL.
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
int TYPE;
float radius;
float sharpness;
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
const int M=1;
const mat3 rgb2ycbcr=mat3(0.299,-0.168736,0.5,0.587,-0.331264,-0.418688,0.114,0.5,-0.081312);
vec3 rgb2gray=vec3(0.299,0.587,0.114);
const mat3 ycbcr2rgb=mat3(1.0,1.0,1.0,0.0,-0.344136,1.772,1.402,-0.714136,0.0);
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
        vec4 fragColor = vec4(0);
        vec2 step=vec2(1.0)/(acScreenSize)*radius;
        vec4 srcColor=_ac_tex(acScreenNorm.st);
        vec3 color=vec3(0);
        float p1=dot(rgb2gray,(_ac_tex(acScreenNorm.st+step*vec2(-1,-1)).rgb));
        float p2=dot(rgb2gray,(_ac_tex(acScreenNorm.st+step*vec2(0,-1)).rgb));
        float p3=dot(rgb2gray,(_ac_tex(acScreenNorm.st+step*vec2(1,-1)).rgb));
        float p4=dot(rgb2gray,(_ac_tex(acScreenNorm.st+step*vec2(-1,0)).rgb));
        float p5=dot(rgb2gray,(srcColor.rgb));
        float p6=dot(rgb2gray,(_ac_tex(acScreenNorm.st+step*vec2(1,0)).rgb));
        float p7=dot(rgb2gray,(_ac_tex(acScreenNorm.st+step*vec2(-1,1)).rgb));
        float p8=dot(rgb2gray,(_ac_tex(acScreenNorm.st+step*vec2(0,1)).rgb));
        float p9=dot(rgb2gray,(_ac_tex(acScreenNorm.st+step*vec2(1,1)).rgb));
        float f1=2.0*p5-p4-p6;
        float f2=2.0*p5-p2-p8;
        float f3=2.0*p5-p3-p7;
        float f4=2.0*p5-p1-p9;
        float maxf=max(max(max(abs(f1),abs(f2)),abs(f3)),abs(f4));
        vec3 ycbcr=rgb2ycbcr*srcColor.rgb;
        float f = 0.0;
        if(TYPE==0){
            f=f1;
        }
        else if(TYPE==1){
            f=f2;
        }
        else if(TYPE==2){
            f=f3;
        }
        else if(TYPE==3){
            f=f4;
        }
        color=ycbcr2rgb*((ycbcr+vec3(sharpness*f*0.5,0,0)));
        fragColor=vec4(color,srcColor.a);
        _ac_out=mix(texColor,fragColor,alpha)*texColor.a;
    }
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
    TYPE = int(floor(p_TYPE + 0.5));
    radius = p_radius;
    sharpness = p_sharpness;
    alpha = p_alpha;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
