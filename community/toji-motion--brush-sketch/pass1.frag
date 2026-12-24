// Brush Sketch - ported to AUREA GLSL from SkSL.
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
float RADIUSS;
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
void _ac_main(){
    if(1==0){
        _ac_out=_ac_tex(acScreenNorm.st);
    }
    else if(1==1){
        vec4 texColor=_ac_tex(acScreenNorm);
        vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
        vec2 image_size=(acScreenSize);
        vec2 iResolution=vec2(acScreenSize.x,acScreenSize.y);
        vec2 TanRyu = vec2(0);
        TanRyu=acScreenNorm.st;
        int radius=int(RADIUSS);
        vec4 fragColor = vec4(0);
        vec2 src_size=vec2(1.0/iResolution.x,1.0/iResolution.y);
        vec2 uv=TanRyu;
        float n=float((radius+1)*(radius+1));
        int i = 0;
        int j = 0;
        vec3 m0=vec3(0.0);
        vec3 m1=vec3(0.0);
        vec3 m2=vec3(0.0);
        vec3 m3=vec3(0.0);
        vec3 s0=vec3(0.0);
        vec3 s1=vec3(0.0);
        vec3 s2=vec3(0.0);
        vec3 s3=vec3(0.0);
        vec3 c = vec3(0);
        {
            int j=-radius;
            for(int _ac_l2=0; _ac_l2<1024; _ac_l2++){
                if(_ac_l2>0){
                    ++j;
                }
                if(!(j<=0))break;
                {
                    {
                        int i=-radius;
                        for(int _ac_l1=0; _ac_l1<1024; _ac_l1++){
                            if(_ac_l1>0){
                                ++i;
                            }
                            if(!(i<=0))break;
                            {
                                c=_ac_tex(uv+vec2(i,j)*src_size).rgb;
                                m0+=c;
                                s0+=c*c;
                            }
                        }
                    }
                }
            }
        }
        {
            int j=-radius;
            for(int _ac_l4=0; _ac_l4<1024; _ac_l4++){
                if(_ac_l4>0){
                    ++j;
                }
                if(!(j<=0))break;
                {
                    {
                        int i=0;
                        for(int _ac_l3=0; _ac_l3<1024; _ac_l3++){
                            if(_ac_l3>0){
                                ++i;
                            }
                            if(!(i<=radius))break;
                            {
                                c=_ac_tex(uv+vec2(i,j)*src_size).rgb;
                                m1+=c;
                                s1+=c*c;
                            }
                        }
                    }
                }
            }
        }
        {
            int j=0;
            for(int _ac_l6=0; _ac_l6<1024; _ac_l6++){
                if(_ac_l6>0){
                    ++j;
                }
                if(!(j<=radius))break;
                {
                    {
                        int i=0;
                        for(int _ac_l5=0; _ac_l5<1024; _ac_l5++){
                            if(_ac_l5>0){
                                ++i;
                            }
                            if(!(i<=radius))break;
                            {
                                c=_ac_tex(uv+vec2(i,j)*src_size).rgb;
                                m2+=c;
                                s2+=c*c;
                            }
                        }
                    }
                }
            }
        }
        {
            int j=0;
            for(int _ac_l8=0; _ac_l8<1024; _ac_l8++){
                if(_ac_l8>0){
                    ++j;
                }
                if(!(j<=radius))break;
                {
                    {
                        int i=-radius;
                        for(int _ac_l7=0; _ac_l7<1024; _ac_l7++){
                            if(_ac_l7>0){
                                ++i;
                            }
                            if(!(i<=0))break;
                            {
                                c=_ac_tex(uv+vec2(i,j)*src_size).rgb;
                                m3+=c;
                                s3+=c*c;
                            }
                        }
                    }
                }
            }
        }
        float min_sigma2=1e+2;
        m0/=n;
        s0=abs(s0/n-m0*m0);
        float sigma2=s0.r+s0.g+s0.b;
        if(sigma2<min_sigma2){
            min_sigma2=sigma2;
            fragColor=vec4(m0,1.0);
        }
        m1/=n;
        s1=abs(s1/n-m1*m1);
        sigma2=s1.r+s1.g+s1.b;
        if(sigma2<min_sigma2){
            min_sigma2=sigma2;
            fragColor=vec4(m1,1.0);
        }
        m2/=n;
        s2=abs(s2/n-m2*m2);
        sigma2=s2.r+s2.g+s2.b;
        if(sigma2<min_sigma2){
            min_sigma2=sigma2;
            fragColor=vec4(m2,1.0);
        }
        m3/=n;
        s3=abs(s3/n-m3*m3);
        sigma2=s3.r+s3.g+s3.b;
        if(sigma2<min_sigma2){
            min_sigma2=sigma2;
            fragColor=vec4(m3,1.0);
        }
        vec4 factor=mix(texColorX,fragColor,1.0);
        _ac_out=mix(texColor,factor,alpha)*texColor.a;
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
    RADIUSS = p_RADIUSS;
    alpha = p_alpha;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
