// Hexagon Blur - ported to AUREA GLSL from SkSL.
// Source: Toji Motion and Tanryu, collected by anxyis. Licence: GPL-3.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return textureLod(fb1, p / aurea.region.zw, 0.0); }
vec4 screen;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
float NUM_SAMPLES;
float STRENGTH;
float hardness;
float alpha;
float iter;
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
vec3 srgb2lin(vec3 c){
    return c*c;
}
vec3 lin2srgb(vec3 c){
    return sqrt(c);
}
float hash12n(vec2 p){
    p=fract(p*vec2(5.3987,5.4421));
    p+=dot(p.yx,p.xy+vec2(21.5351,14.3137));
    return fract(p.x*p.y*95.4307);
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec2 image_size=(acScreenSize);
    vec2 iResolution=vec2(acScreenSize.x,acScreenSize.y);
    vec2 TanRyu = vec2(0);
    TanRyu=acScreenNorm;
    vec4 fragColor = vec4(0);
    vec2 uv=TanRyu;
    vec3 sumcol0=vec3(0.0);
    {
        vec2 blurdir=vec2(1.0,0.577350269189626);
        vec2 blurvec=normalize(blurdir)/iResolution.xy;
        vec2 p0=uv-0.5*STRENGTH*blurvec;
        vec2 p1=uv+0.5*STRENGTH*blurvec;
        vec2 stepvec=(p1-p0)/NUM_SAMPLES;
        vec2 p=p0;
        {
            int i=0;
            for(int _ac_l1=0; _ac_l1<32; _ac_l1++){
                if(_ac_l1>0){
                    ++i;
                }
                if(!(i<int(NUM_SAMPLES)))break;
                {
                    sumcol0+=srgb2lin(_ac_tex(p).rgb);
                    p+=stepvec;
                }
            }
        }
        sumcol0/=float(NUM_SAMPLES);
    }
    vec3 sumcol1=vec3(0.0);
    {
        vec2 blurdir=vec2(-1.0,0.577350269189626);
        vec2 blurvec=normalize(blurdir)/iResolution.xy;
        vec2 p0=uv-0.5*STRENGTH*blurvec;
        vec2 p1=uv+0.5*STRENGTH*blurvec;
        vec2 stepvec=(p1-p0)/NUM_SAMPLES;
        vec2 p=p0;
        {
            int i=0;
            for(int _ac_l2=0; _ac_l2<32; _ac_l2++){
                if(_ac_l2>0){
                    ++i;
                }
                if(!(i<int(NUM_SAMPLES)))break;
                {
                    sumcol1+=srgb2lin(_ac_tex(p).rgb);
                    p+=stepvec;
                }
            }
        }
        sumcol1/=NUM_SAMPLES;
    }
    vec3 sumcol=min(sumcol0,sumcol1);
    fragColor=vec4(lin2srgb(sumcol),1.0);
    vec4 factor=mix(texColorX,fragColor,1.0);
    vec4 resultfinal = vec4(0);
    resultfinal=(factor*hardness)*texColor.a;
    _ac_out=mix(texColor,resultfinal,alpha);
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
    NUM_SAMPLES = p_NUM_SAMPLES;
    STRENGTH = p_STRENGTH;
    hardness = p_hardness;
    alpha = p_alpha;
    iter = p_iter;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = (p_iter >= 2.5) ? sk_main(sk_coord) : textureLod(fb1, uv, 0.0);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
