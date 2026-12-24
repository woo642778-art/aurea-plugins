// Dithering - ported to AUREA GLSL from SkSL.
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
vec4 sk_backdrop(vec2 p) { if (!p_backdrop_connected) return vec4(0.0); vec4 c = textureLod(p_backdrop, p / aurea.region.zw, 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 screen;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
int type;
float scale;
float amount;
float angle;
float satt;
float exposure;
float gamma;
float brightness;
float contrast;
float highlights;
float shadows;
float offset;
float alpha;
float greyscale_on;
float inv_on;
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
vec2 acLayerNorm = vec2(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec4 _ac_tex_backdrop(vec2 uv) { return vec4(sk_backdrop(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
vec3 colorTemperatureToRGB(const in float kelvin){
    mat3 m=(kelvin<=6500.0)?mat3(vec3(0.0,-2902.1955373783176,-8257.7997278925690),vec3(0.0,1669.5803561666639,2575.2827530017594),vec3(1.0,1.3302673723350029,1.8993753891711275)):mat3(vec3(1745.0425298314172,1216.6168361476490,-8257.7997278925690),vec3(-2666.3474220535695,-2173.1012343082230,2575.2827530017594),vec3(0.55995389139931482,0.70381203140554553,1.8993753891711275));
    return mix(clamp(vec3(m[0]/(vec3(clamp(kelvin,1000.0,40000.0))+m[1])+m[2]),vec3(0.0),vec3(1.0)),vec3(1.0),sk_smoothstep(1000.0,0.0,kelvin));
}
vec3 rotUV(vec3 yuv,float degrees){
    float rad=degrees*0.0174533;
    mat3 rmat=mat3(1.0,0.0,0.0,0.0,cos(rad),sin(rad),0.0,-sin(rad),cos(rad));
    return yuv*rmat;
}
vec3 hsv2rgb(vec3 c){
    vec4 K=vec4(1.0,2.0/3.0,1.0/3.0,3.0);
    vec3 p=abs(fract(c.xxx+K.xyz)*6.0-K.www);
    return c.z*mix(K.xxx,clamp(p-K.xxx,0.0,1.0),c.y);
}
void _ac_main(){
    if(1==0){
        _ac_out=_ac_tex(acScreenNorm.st);
    }
    else if(1==1){
        mat3 rgb2yuv=mat3(0.299,0.587,0.114,-0.14713,-0.28886,0.436,0.615,-0.51499,-0.10001);
        mat3 yuv2rgb=mat3(1.0,0.0,1.13983,1.0,-0.39465,-0.58060,1.0,2.03211,0.0);
        float rad=360.0*0.0174533;
        mat3 huemat=mat3(1.0,0.0,0.0,0.0,cos(rad),sin(rad),0.0,-sin(rad),cos(rad));
        vec4 channel = vec4(0);
        vec4 texColor=_ac_tex(acScreenNorm);
        vec4 lift=mix(_ac_tex_backdrop(acScreenNorm)*texColor.a,texColor,0.0);
        vec4 realTexture=false?lift:texColor;
        float luminanceX=dot(realTexture.rgb,luminanceWeighting);
        vec2 s=step(vec2(0.0,0.0),acLayerNorm)-step(vec2(1.0,1.0),acLayerNorm);
        float maskFactor=s.x*s.y;
        vec4 outColor=vec4(0.0);
        if(realTexture.a>0.0)realTexture.rgb/=realTexture.a;
        if(0==0){
            outColor.r=realTexture.r;
        }
        else if(0==1){
            outColor.r=realTexture.g;
        }
        else if(0==2){
            outColor.r=realTexture.b;
        }
        else if(0==3){
            outColor.r=realTexture.a;
        }
        else if(0==4){
            outColor.r=luminanceX;
        }
        else if(0==5){
            outColor.r=0.0;
        }
        else {
            outColor.r=1.0;
        }
        if(1==0){
            outColor.g=realTexture.r;
        }
        else if(1==1){
            outColor.g=realTexture.g;
        }
        else if(1==2){
            outColor.g=realTexture.b;
        }
        else if(1==3){
            outColor.g=realTexture.a;
        }
        else if(1==4){
            outColor.g=luminanceX;
        }
        else if(1==5){
            outColor.g=0.0;
        }
        else {
            outColor.g=1.0;
        }
        if(2==0){
            outColor.b=realTexture.r;
        }
        else if(2==1){
            outColor.b=realTexture.g;
        }
        else if(2==2){
            outColor.b=realTexture.b;
        }
        else if(2==3){
            outColor.b=realTexture.a;
        }
        else if(2==4){
            outColor.b=luminanceX;
        }
        else if(2==5){
            outColor.b=0.0;
        }
        else {
            outColor.b=1.0;
        }
        if(3==0){
            outColor.a=realTexture.r;
        }
        else if(3==1){
            outColor.a=realTexture.g;
        }
        else if(3==2){
            outColor.a=realTexture.b;
        }
        else if(3==3){
            outColor.a=realTexture.a;
        }
        else if(3==4){
            outColor.a=luminanceX;
        }
        else if(3==5){
            outColor.a=0.0;
        }
        else {
            outColor.a=1.0;
        }
        outColor.rgb*=outColor.a;
        channel=outColor*maskFactor;
        vec4 highshadow = vec4(0);
        float luminance=dot(channel.rgb,luminanceWeighting);
        float clampedShadows=clamp(shadows,1.0,2.0);
        float shadow=clamp((sk_pow(luminance,1.0/clampedShadows)+(-0.76)*sk_pow(luminance,2.0/clampedShadows))-luminance,0.0,1.0);
        float highlight=clamp((1.0-(sk_pow(1.0-luminance,1.0/(2.0-highlights))+(-0.8)*sk_pow(1.0-luminance,2.0/(2.0-highlights))))-luminance,-1.0,0.0);
        vec3 result=vec3(0.0,0.0,0.0)+((luminance+shadow+highlight)-0.0)*((channel.rgb-vec3(0.0,0.0,0.0))/(luminance-0.0));
        float contrastedLuminance=((luminance-0.5)*1.5)+0.5;
        float whiteInterp=contrastedLuminance*contrastedLuminance*contrastedLuminance;
        float whiteTarget=clamp(highlights,1.0,2.0)-1.0;
        result=mix(result,vec3(1.0),whiteInterp*whiteTarget);
        float invContrastedLuminance=1.0-contrastedLuminance;
        float blackInterp=invContrastedLuminance*invContrastedLuminance*invContrastedLuminance;
        float blackTarget=1.0-clamp(shadows,0.0,1.0);
        result=mix(result,vec3(0.0),blackInterp*blackTarget);
        highshadow=vec4(result.rgb,channel.a);
        vec4 exsat = vec4(0);
        vec4 afterHs=mix(channel,highshadow,1.0)*channel.a;
        afterHs.rgb=sk_pow(afterHs.rgb,vec3(1.0/1.0,1.0/1.0,1.0/1.0));
        vec3 rgb=afterHs.rgb;
        float a=afterHs.a;
        vec3 yuv=rgb*rgb2yuv;
        float origSat=min(1.0,length(yuv.yz)*2.5);
        vec2 satUV=yuv.yz*1.0;
        yuv.yz=mix(satUV,yuv.yz,origSat);
        yuv.yz=yuv.yz*(0.0+1.0);
        rgb=yuv*yuv2rgb;
        rgb=rgb+vec3(offset)*a;
        rgb=sk_pow(rgb,vec3(1.0/gamma));
        rgb=rgb*sk_pow(2.0,exposure);
        rgb=mix(rgb,rgb*colorTemperatureToRGB(6.5*1000.0),0.8);
        exsat=vec4(rgb,a);
        vec4 bright = vec4(0);
        vec3 rgbx=exsat.rgb;
        float ax=exsat.a;
        vec3 yuvbc=rgbx*rgb2yuv;
        yuvbc.x=(yuvbc.x-0.5*ax)*(contrast+1.0)+0.5*ax+brightness*ax;
        rgbx=yuvbc*yuv2rgb;
        bright=vec4(rgbx,a);
        vec4 huecolor = vec4(0);
        vec3 rgbxx=bright.rgb;
        float axx=bright.a;
        vec3 yuvhue=rgbxx*rgb2yuv;
        yuvhue=yuvhue*huemat;
        rgbxx=yuvhue*yuv2rgb;
        huecolor=vec4(rgbxx,a);
        _ac_out=huecolor;
    }
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    vec3 _ac_c = fromLayer * vec3(layer * 0.5, 1.0);
    vec2 _ac_scale = vec2(length(fromLayer[0].xy), length(fromLayer[1].xy));
    acLayerSize = layer * _ac_scale;
    vec3 _ac_w = toLayer * vec3(coord, 1.0);
    acLayerNorm = (_ac_w.xy / _ac_w.z) / max(layer, vec2(1.0));
    acLayerNorm.y = 1.0 - acLayerNorm.y;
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
    scale = p_scale;
    amount = p_amount;
    angle = degrees(p_angle);
    satt = p_satt;
    exposure = p_exposure;
    gamma = p_gamma;
    brightness = p_brightness;
    contrast = p_contrast;
    highlights = p_highlights;
    shadows = p_shadows;
    offset = p_offset;
    alpha = p_alpha;
    greyscale_on = p_greyscale_on;
    inv_on = p_inv_on;
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
