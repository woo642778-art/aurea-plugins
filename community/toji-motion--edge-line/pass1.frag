// Edge Line - ported to AUREA GLSL from SkSL.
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
float smoothing;
float threshold;
float amp;
float alpha;
vec4 color2;
vec4 color1;
int blendMode;
float fix_on;
float newMode_on;
float invert_on;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
void _ac_main(){
    vec2 st=acScreenNorm;
    vec2 fragSize=vec2(1.0)/(acScreenSize)*smoothing;
    float w=dot(vec3(1.0),_ac_tex(vec2(acScreenNorm.x-fragSize.x,acScreenNorm.y)).rgb*luminanceWeighting);
    float e=dot(vec3(1.0),_ac_tex(vec2(acScreenNorm.x+fragSize.x,acScreenNorm.y)).rgb*luminanceWeighting);
    float n=dot(vec3(1.0),_ac_tex(vec2(acScreenNorm.x,acScreenNorm.y+fragSize.y)).rgb*luminanceWeighting);
    float s=dot(vec3(1.0),_ac_tex(vec2(acScreenNorm.x,acScreenNorm.y-fragSize.y)).rgb*luminanceWeighting);
    float nw=dot(vec3(1.0),_ac_tex(vec2(acScreenNorm.x-fragSize.x,acScreenNorm.y+fragSize.y)).rgb*luminanceWeighting);
    float ne=dot(vec3(1.0),_ac_tex(vec2(acScreenNorm.x+fragSize.x,acScreenNorm.y+fragSize.y)).rgb*luminanceWeighting);
    float sw=dot(vec3(1.0),_ac_tex(vec2(acScreenNorm.x-fragSize.x,acScreenNorm.y-fragSize.y)).rgb*luminanceWeighting);
    float se=dot(vec3(1.0),_ac_tex(vec2(acScreenNorm.x+fragSize.x,acScreenNorm.y-fragSize.y)).rgb*luminanceWeighting);
    float v=nw*3.0+n*10.0+ne*3.0+sw*-3.0+s*-10.0+se*-3.0;
    float h=nw*-3.0+w*-10.0+sw*-3.0+ne*3.0+e*10.0+se*3.0;
    vec4 texColor=_ac_tex(acScreenNorm);
    if((fix_on>0.5)){
        v*=v;
        h*=h;
    }
    v*=amp;
    h*=amp;
    float g=clamp(sqrt(h*h+v*v)-threshold,0.0,1.0);
    float edge=sqrt(h*h+v*v);
    vec4 keyColor=vec4(1,1,1,1);
    vec4 colour=vec4(edge*keyColor.r,edge*keyColor.g,edge*keyColor.b,1.0);
    vec4 edgeLine=clamp(colour-threshold,0.0,1.0)*1.0/(1.0-threshold);
    vec4 edgeNew=vec4(1.0-edgeLine.r,1.0-edgeLine.g,1.0-edgeLine.b,edgeLine.a)*texColor.a;
    vec4 edgeOld = vec4(0);
    vec4 edgeNewFinal = vec4(0);
    const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
    vec4 edgeFinal = vec4(0);
    float luminance=dot(edgeNew.rgb,luminanceWeighting);
    edgeFinal=mix(color1,color2,luminance)*edgeNew.a;
    vec4 xnxx=edgeFinal;
    if((invert_on>0.5)){
        edgeNewFinal=vec4(1.0-xnxx.r,1.0-xnxx.g,1.0-xnxx.b,xnxx.a)*texColor.a;
        edgeOld=vec4(g,g,g,1.0)*texColor;
    }
    else {
        edgeNewFinal=edgeFinal*texColor.a;
        edgeOld=vec4(1.0-g,1.0-g,1.0-g,1.0)*texColor.a;
    }
    vec4 factor=(newMode_on>0.5)?edgeNewFinal:edgeOld;
    vec4 resultfinal = vec4(0);
    if(blendMode==0){
        resultfinal=factor*texColor.a;
    }
    else if(blendMode==1){
        vec4 c=factor+vec4(1.0)*(1.0-factor.a);
        resultfinal=vec4((texColor.rgb/texColor.a)*c.rgb,1.0)*texColor.a;
    }
    else if(blendMode==2){
        resultfinal=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-factor.rgb)),1.0)*texColor.a;
    }
    _ac_out=mix(texColor,resultfinal,alpha);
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
    smoothing = p_smoothing;
    threshold = p_threshold;
    amp = p_amp;
    alpha = p_alpha;
    color2 = p_color2;
    color1 = p_color1;
    blendMode = int(floor(p_blendMode + 0.5));
    fix_on = p_fix_on;
    newMode_on = p_newMode_on;
    invert_on = p_invert_on;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
