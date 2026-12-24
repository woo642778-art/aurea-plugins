// Chromatic Abberation - ported to AUREA GLSL from SkSL.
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
float amp;
float rgbsplit;
float alphaa;
float new_on;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
mat2 rot2m(float a){
    float s=sin(a);
    float c=cos(a);
    return mat2(c,-s,s,c);
}
vec2 computeUVnew(vec2 uv,float k,float kcube){
    vec2 offsetScale=vec2(1.0,1.0);
    if(acScreenSize.y>acScreenSize.x){
        offsetScale.x*=acScreenSize.x/acScreenSize.y;
    }
    else {
        offsetScale.y*=acScreenSize.y/acScreenSize.x;
    }
    uv*=offsetScale;
    vec2 t=uv-(offsetScale*0.5);
    float r2=t.x*t.x+t.y*t.y;
    float f=0.0;
    if(kcube==0.0){
        f=1.0+r2*k;
    }
    else {
        f=1.0+r2*(k+kcube*sqrt(r2));
    }
    vec2 nUv=f*t+(offsetScale*0.5);
    return nUv/offsetScale;
}
vec2 computeUV(vec2 uv,float k,float kcube){
    vec2 t=uv-0.5;
    float r2=t.x*t.x+t.y*t.y;
    float f=0.0;
    if(kcube==0.0){
        f=1.0+r2*k;
    }
    else {
        f=1.0+r2*(k+kcube*sqrt(r2));
    }
    vec2 nUv=f*t+0.5;
    nUv.y=nUv.y;
    return nUv;
}
void _ac_main(){
    if(1==0){
        _ac_out=_ac_tex(acScreenNorm.st);
    }
    else if(1==1){
        vec4 result = vec4(0);
        vec2 uv=acScreenNorm;
        float k=0.0;
        float kcube=amp;
        if(kcube<-1.0){
            kcube=kcube*kcube*-1.0;
        }
        float offset=rgbsplit;
        result=vec4(0.0);
        if((new_on>0.5)){
            float red=(_ac_tex(computeUVnew(vec2(uv.x,uv.y),k+offset,kcube)).r);
            float green=(_ac_tex(computeUVnew(vec2(uv.x,uv.y),k,kcube)).g);
            float blue=(_ac_tex(computeUVnew(vec2(uv.x,uv.y),k-offset,kcube)).b);
            result=vec4(red,green,blue,1.0);
        }
        else {
            float red=_ac_tex(computeUV(vec2(uv.x,uv.y),k+offset,kcube)).r;
            float green=_ac_tex(computeUV(vec2(uv.x,uv.y),k,kcube)).g;
            float blue=_ac_tex(computeUV(vec2(uv.x,uv.y),k-offset,kcube)).b;
            result=vec4(red,green,blue,1.0);
        }
        vec4 texColor=_ac_tex(acScreenNorm);
        _ac_out=mix(texColor,result,alphaa)*texColor.a;
    }
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    amp = p_amp;
    rgbsplit = p_rgbsplit;
    alphaa = p_alphaa;
    new_on = p_new_on;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
