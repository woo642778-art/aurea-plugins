// New Sharpen - ported to AUREA GLSL from SkSL.
// Source: Toji Motion and Tanryu, collected by anxyis. Licence: GPL-3.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return textureLod(fb3, p / aurea.region.zw, 0.0); }
vec4 sk_b0(vec2 p) { return textureLod(t4_b0, p / aurea.region.zw, 0.0); }
vec4 sk_b1(vec2 p) { return textureLod(t4_b1, p / aurea.region.zw, 0.0); }
vec4 sk_b2(vec2 p) { return textureLod(t4_b2, p / aurea.region.zw, 0.0); }
vec4 screen;
float strength;
float brig;
float iter;
float whiteonly_on;
float bluredonly_on;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec4 _ac_tex_b0(vec2 uv) { return vec4(sk_b0(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec4 _ac_tex_b1(vec2 uv) { return vec4(sk_b1(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec4 _ac_tex_b2(vec2 uv) { return vec4(sk_b2(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    if(strength<=0.005){
        _ac_out=_ac_tex(acScreenNorm);
    }
    else {
        if(3==0){
            _ac_out=_ac_tex(acScreenNorm);
        }
        else if(3==1){
            _ac_out=_ac_tex_b0(acScreenNorm);
        }
        else if(3==2){
            float angle=0.0;
            float actualStrength=strength/4.0/iter;
            vec2 texelSize=1.0/vec2((acScreenSize*0.5));
            float rad=angle*0.0174533;
            vec2 velocity=vec2(cos(rad)*actualStrength,-sin(rad)*actualStrength);
            float speed=length(velocity/texelSize);
            int nSamples=int(clamp(speed,2.01,100.01));
            vec4 outColor=_ac_tex_b1(acScreenNorm.st);
            {
                int i=1;
                for(int _ac_l1=0; _ac_l1<1024; _ac_l1++){
                    if(_ac_l1>0){
                        i++;
                    }
                    if(!(i<nSamples))break;
                    {
                        vec2 offset=velocity*(float(i)/float(nSamples-1));
                        outColor+=_ac_tex_b1(acScreenNorm.st+offset);
                        outColor+=_ac_tex_b1(acScreenNorm.st-offset);
                    }
                }
            }
            vec4 result=outColor/float(nSamples*2-1);
            _ac_out=result;
        }
        else {
            float angle=90.0;
            float actualStrength=strength/4.0/iter;
            vec2 texelSize=1.0/vec2((acScreenSize*0.5));
            float rad=angle*0.0174533;
            vec2 velocity=vec2(cos(rad)*actualStrength,-sin(rad)*actualStrength);
            float speed=length(velocity/texelSize);
            int nSamples=int(clamp(speed,2.01,100.01));
            vec4 outColor=_ac_tex_b2(acScreenNorm.st);
            vec4 manColor=_ac_tex(acScreenNorm.st);
            {
                int i=1;
                for(int _ac_l2=0; _ac_l2<1024; _ac_l2++){
                    if(_ac_l2>0){
                        i++;
                    }
                    if(!(i<nSamples))break;
                    {
                        vec2 offset=velocity*(float(i)/float(nSamples-1));
                        outColor+=_ac_tex_b2(acScreenNorm.st+offset);
                        outColor+=_ac_tex_b2(acScreenNorm.st-offset);
                    }
                }
            }
            vec4 result=outColor/float(nSamples*2-1);
            vec4 blured=(manColor-result)*brig;
            float red=blured.r;
            float green=blured.g;
            float blue=blured.g;
            float all=(red+green+blue)/3.0;
            vec4 whiteColour=vec4(0.0);
            if((whiteonly_on>0.5)){
                whiteColour=vec4(all,all,all,1.0)*texColor.a;
            }
            else {
                whiteColour=blured;
            }
            if((bluredonly_on>0.5)){
                _ac_out=whiteColour;
            }
            else {
                _ac_out=1.0-(1.0-manColor)*(1.0-whiteColour);
            }
        }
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
    strength = p_strength;
    brig = p_brig;
    iter = p_iter;
    whiteonly_on = p_whiteonly_on;
    bluredonly_on = p_bluredonly_on;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = (p_iter >= 4.5) ? sk_main(sk_coord) : textureLod(fb3, uv, 0.0);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
