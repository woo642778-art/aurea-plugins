// Quality Group Fixer - ported to AUREA GLSL from SkSL.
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
vec4 sk_b0(vec2 p) { return textureLod(t0_b0, p / aurea.region.zw, 0.0); }
vec4 sk_b1(vec2 p) { return textureLod(t0_b1, p / aurea.region.zw, 0.0); }
vec4 screen;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 acPreviewSize = vec2(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec4 _ac_tex_b0(vec2 uv) { return vec4(sk_b0(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec4 _ac_tex_b1(vec2 uv) { return vec4(sk_b1(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec4 blurInternal_u_downImg(vec2 texOffset,vec2 st,float numBlurPixelsPerSide){
    if(0.0<=0.0)return vec4(0,0,0,0);
    const float PI=3.14159265;
    float adjSigma=numBlurPixelsPerSide/2.14596602;
    vec3 incrementalGaussian = vec3(0);
    incrementalGaussian.x=1.0/(sqrt(2.0*PI)*adjSigma);
    incrementalGaussian.y=exp(-0.5/(adjSigma*adjSigma));
    incrementalGaussian.z=incrementalGaussian.y*incrementalGaussian.y;
    vec4 avgValue=vec4(0.0,0.0,0.0,0.0);
    float coefficientSum=0.0;
    avgValue+=(_ac_tex_b0(st).rgba*incrementalGaussian.x);
    coefficientSum+=incrementalGaussian.x;
    {
        float i=1.0;
        for(int _ac_l1=0; _ac_l1<1024; _ac_l1++){
            if(_ac_l1>0){
                i+=2.0;
            }
            if(!(i<=numBlurPixelsPerSide))break;
            {
                float offset0=i;
                float offset1=i+1.0;
                incrementalGaussian.xy*=incrementalGaussian.yz;
                coefficientSum+=(2.0*incrementalGaussian.x);
                float weight0=incrementalGaussian.x;
                incrementalGaussian.xy*=incrementalGaussian.yz;
                coefficientSum+=(2.0*incrementalGaussian.x);
                float weight1=incrementalGaussian.x;
                float weightL=weight0+weight1;
                float offsetL=(offset0*weight0+offset1*weight1)/weightL;
                vec2 stL=clamp(st-offsetL*texOffset,vec2(0.0,0.0),vec2(1.0,1.0));
                vec2 stR=clamp(st+offsetL*texOffset,vec2(0.0,0.0),vec2(1.0,1.0));
                avgValue+=(_ac_tex_b0(stL)*weightL);
                avgValue+=(_ac_tex_b0(stR)*weightL);
            }
        }
    }
    return avgValue/coefficientSum;
}
vec4 blurInternal_u_hblur(vec2 texOffset,vec2 st,float numBlurPixelsPerSide){
    if(0.0<=0.0)return vec4(0,0,0,0);
    const float PI=3.14159265;
    float adjSigma=numBlurPixelsPerSide/2.14596602;
    vec3 incrementalGaussian = vec3(0);
    incrementalGaussian.x=1.0/(sqrt(2.0*PI)*adjSigma);
    incrementalGaussian.y=exp(-0.5/(adjSigma*adjSigma));
    incrementalGaussian.z=incrementalGaussian.y*incrementalGaussian.y;
    vec4 avgValue=vec4(0.0,0.0,0.0,0.0);
    float coefficientSum=0.0;
    avgValue+=(_ac_tex_b1(st).rgba*incrementalGaussian.x);
    coefficientSum+=incrementalGaussian.x;
    {
        float i=1.0;
        for(int _ac_l2=0; _ac_l2<1024; _ac_l2++){
            if(_ac_l2>0){
                i+=2.0;
            }
            if(!(i<=numBlurPixelsPerSide))break;
            {
                float offset0=i;
                float offset1=i+1.0;
                incrementalGaussian.xy*=incrementalGaussian.yz;
                coefficientSum+=(2.0*incrementalGaussian.x);
                float weight0=incrementalGaussian.x;
                incrementalGaussian.xy*=incrementalGaussian.yz;
                coefficientSum+=(2.0*incrementalGaussian.x);
                float weight1=incrementalGaussian.x;
                float weightL=weight0+weight1;
                float offsetL=(offset0*weight0+offset1*weight1)/weightL;
                vec2 stL=clamp(st-offsetL*texOffset,vec2(0.0,0.0),vec2(1.0,1.0));
                vec2 stR=clamp(st+offsetL*texOffset,vec2(0.0,0.0),vec2(1.0,1.0));
                avgValue+=(_ac_tex_b1(stL)*weightL);
                avgValue+=(_ac_tex_b1(stR)*weightL);
            }
        }
    }
    return avgValue/coefficientSum;
}
void _ac_main(){
    if(2==0){
        _ac_out=_ac_tex(acScreenNorm.st);
    }
    else if(2==1){
        float kernelSize=0.0/2.0*1.14/4.0/3.0*length(acPreviewSize);
        vec2 texOffset=vec2(1.0/(acScreenSize*0.5).x,0.0);
        _ac_out=blurInternal_u_downImg(texOffset,acScreenNorm.st,kernelSize);
    }
    else {
        float kernelSize=0.0/2.0*1.14/4.0/3.0*length(acPreviewSize);
        vec2 texOffset=vec2(0.0,1.0/(acScreenSize*0.5).y);
        vec4 result=blurInternal_u_hblur(texOffset,acScreenNorm.st,kernelSize);
        _ac_out=0.0<=0.0?_ac_tex(acScreenNorm.st):result;
    }
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    acPreviewSize = screen.zw;
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
