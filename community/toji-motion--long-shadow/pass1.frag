// [X] Long Shadow+ - ported to AUREA GLSL from SkSL.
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
float size_;
float angle;
float alpha;
float solidity;
float fill;
float fade;
int fadeType;
vec4 color1;
vec4 color2;
int gradType;
vec2 position;
float scale;
float angleg;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 acLayerSize = vec2(0);
vec2 acLayerCenter = vec2(0);
vec2 acLayerCenterNorm = vec2(0);
vec2 acLayerPivot = vec2(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
mat2 rot2m(float a){
    float s=sin(a);
    float c=cos(a);
    return mat2(c,-s,s,c);
}
float projectAndClampDist(vec2 a,vec2 b){
    return clamp(dot(a,b)/dot(b,b),0.0,1.0);
}
void _ac_main(){
    vec2 TanRyu = vec2(0);
    TanRyu=acScreenNorm;
    TanRyu/=scale;
    TanRyu*=rot2m((0.0+angleg)*0.0174533);
    TanRyu+=vec2((0.0+position.x),(0.0+position.y))*vec2(-1.0,1.0)/500.0;
    float t = 0.0;
    if(gradType==0){
        t=TanRyu.x;
    }
    else if(gradType==1){
        t=length(TanRyu-0.5)*2.0;
    }
    else if(gradType==2){
        vec2 xy=TanRyu-0.5;
        vec2 zw=vec2(0,1.0);
        float a=atan(xy.x,xy.y);
        float b=atan(zw.x,zw.y);
        t=mod(((a-b)+6.28),6.28)/6.28;
    }
    else {
        t=TanRyu.x;
    }
    t=clamp(t,0.0,1.0);
    vec4 color=mix(color1,color2,t);
    vec2 texelSize=1.0/(acScreenSize);
    float rad=angle*0.0174533;
    vec2 velocity=vec2(cos(rad)*size_,-sin(rad)*size_);
    if(acScreenSize.y>acScreenSize.x){
        velocity.y*=acScreenSize.x/acScreenSize.y;
    }
    else {
        velocity.x*=acScreenSize.y/acScreenSize.x;
    }
    float speed=length(velocity/texelSize);
    int nSamples=int(clamp(speed,1.01,500.01));
    float maxAlpha=0.0;
    float accumAlpha=0.0;
    int minDist=nSamples;
    vec4 baseColor=_ac_tex(acScreenNorm.st);
    {
        int i=1;
        for(int _ac_l1=0; _ac_l1<1024; _ac_l1++){
            if(_ac_l1>0){
                i++;
            }
            if(!(i<nSamples))break;
            {
                vec2 offset=velocity*(float(i)/float(nSamples-1));
                vec2 sampleCoord=acScreenNorm.st-offset;
                float insideTexture=step(0.0,sampleCoord.x)*step(sampleCoord.x,1.0)*step(0.0,sampleCoord.y)*step(sampleCoord.y,1.0);
                float sampAlpha=_ac_tex(sampleCoord).a*insideTexture;
                maxAlpha=max(maxAlpha,sampAlpha);
                if(sampAlpha>0.5){
                    minDist=i<minDist?i:minDist;
                }
                float adjAlpha=sampAlpha*solidity*0.25;
                accumAlpha=adjAlpha+accumAlpha*(1.0-adjAlpha);
            }
        }
    }
    float resultAlpha=mix(accumAlpha,maxAlpha,solidity);
    float dist=0.0;
    if(fadeType==0){
        dist=float(minDist)/float(nSamples);
    }
    else if(fadeType==1){
        dist=projectAndClampDist(acScreenNorm-acLayerCenterNorm,velocity);
    }
    else if(fadeType==2){
        dist=abs((acScreenNorm-acLayerCenterNorm).x)/abs(velocity.x);
    }
    else if(fadeType==3){
        dist=abs((acScreenNorm-acLayerCenterNorm).y)/abs(velocity.y);
    }
    _ac_out=mix(color*alpha*(1.0-dist*fade)*resultAlpha,baseColor,baseColor.a*fill);
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    vec3 _ac_c = fromLayer * vec3(layer * 0.5, 1.0);
    vec2 _ac_scale = vec2(length(fromLayer[0].xy), length(fromLayer[1].xy));
    acLayerSize = layer * _ac_scale;
    acLayerCenter = _ac_c.xy / _ac_c.z - screen.xy;
    acLayerPivot = acLayerCenter;
    acLayerCenterNorm = _ac_norm(acLayerCenter);
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    size_ = p_size;
    angle = degrees(p_angle);
    alpha = p_alpha;
    solidity = p_solidity;
    fill = p_fill;
    fade = p_fade;
    fadeType = int(floor(p_fadeType + 0.5));
    color1 = p_color1;
    color2 = p_color2;
    gradType = int(floor(p_gradType + 0.5));
    position = p_position;
    scale = p_scale;
    angleg = degrees(p_angleg);
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
