// Lightning Sky - ported to AUREA GLSL from SkSL.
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
vec4 color1;
float progressa;
float ktime;
float klength;
float kalpha;
float knum;
float scale;
vec2 position;
vec2 stretch;
float bright;
float alpha;
float angle;
int blendMode;
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 acLayerSize = vec2(0);
vec2 acLayerCenter = vec2(0);
vec2 acLayerCenterNorm = vec2(0);
vec2 acLayerPivot = vec2(0);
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
float hash(float x){
    return fract(21654.6512*sin(385.51*x));
}
float hash(in vec2 p){
    return fract(sin(p.x*15.32+p.y*35.78)*43758.23);
}
vec2 hash2(vec2 p){
    return vec2(hash(p*0.754),hash(1.5743*p.yx+4.5891))-0.5;
}
vec2 hash2b(vec2 p){
    return vec2(hash(p*0.754),hash(1.5743*p+4.5476351));
}
vec2 add=vec2(1.0,0.0);
vec2 noise2(vec2 x){
    vec2 p=floor(x);
    vec2 f=fract(x);
    f=f*f*(3.0-2.0*f);
    vec2 res=mix(mix(hash2(p),hash2(p+add.xy),f.x),mix(hash2(p+add.yx),hash2(p+add.xx),f.x),f.y);
    return res;
}
vec2 fbm2(vec2 x){
    vec2 r=vec2(0.0);
    float a=1.0;
    for(int i=0; i<8; i++){
        r+=abs(noise2(x)+0.5)*a;
        x*=2.0;
        a*=0.5;
    }
    return r;
}
mat2 m2 = mat2(0);
vec2 fbm3(vec2 x){
    vec2 r=vec2(0.0);
    float a=1.0;
    for(int i=0; i<6; i++){
        r+=m2*noise2((x+r)/a)*a;
        r=-0.8*abs(r);
        a*=1.7;
    }
    return r;
}
vec3 storm(vec2 x){
    float t=0.5*progressa;
    float st=sin(t),ct=cos(t);
    m2=mat2(ct,st,-st,ct);
    x=fbm3(x+0.5*progressa)+2.0;
    x*=0.35;
    float c=length(x);
    c=c*c*c;
    vec3 col=vec3(0.6-0.1*x.x,0.7,0.8-0.1*x.y)*c*x.y;
    return clamp(col,0.0,1.0);
}
float dseg(vec2 ba,vec2 pa){
    float h=clamp(dot(pa,ba)/dot(ba,ba),-0.2,1.0);
    return length(pa-ba*h);
}
float arc(vec2 x,vec2 p,vec2 dir){
    vec2 r=p;
    float d=10.0;
    for(int i=0; i<5; i++){
        vec2 s=noise2(r+progressa)+dir;
        d=min(d,dseg(s,x-r));
        r+=s;
    }
    return d*3.0;
}
float thunderbolt(vec2 x,vec2 tgt){
    vec2 r=tgt;
    float d=1000.0;
    float dist=length(tgt-x);
    for(int i=0; i<11; i++){
        if(r.y>x.y+0.5)break;
        vec2 s=(noise2(r+progressa)+vec2(0.0,0.7))*2.0;
        dist=dseg(s*klength,x-r);
        d=min(d,dist);
        r+=s;
        if(i-(i/5)*5==0){
            if(i-(i/10)*10==0)d=min(d,arc(x,r,vec2(0.3,0.5)));
            else d=min(d,arc(x,r,vec2(-0.3,0.5)));
        }
    }
    return exp(-5.0*d)+0.2*exp(-1.0*dist);
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec2 TanRyu = vec2(0);
    TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
    TanRyu.y*=acLayerSize.y/acLayerSize.x;
    TanRyu/=scale;
    TanRyu*=rot2m((0.0+angle)*0.0174533);
    TanRyu+=vec2((-225.0+position.x),(0.0+position.y))*vec2(-1.0,1.0)/500.0;
    vec2 scaleVec = vec2(0);
    scaleVec=vec2(scale*stretch.x,scale*stretch.y);
    TanRyu/=scaleVec;
    vec4 fragColor = vec4(0);
    vec2 p=TanRyu;
    vec2 d = vec2(0);
    vec2 tgt=vec2(1.0,-8.0);
    float c=0.0;
    vec3 col=vec3(0.0);
    float t=hash(floor(5.0*progressa*ktime));
    if(hash(t+2.3)>0.8){
        {
            float i=1.0;
            for(int _ac_l1=0; _ac_l1<6; _ac_l1++){
                if(_ac_l1>0){
                    i++;
                }
                if(!(i<=knum))break;
                {
                    tgt+=8.0*hash2b(tgt+t);
                    c=thunderbolt(p*10.0+2.0*fbm2(5.0*p),tgt);
                    col+=clamp(1.7*color1.rgb*c,0.0,1.0);
                }
            }
        }
    }
    fragColor=vec4(col*kalpha,0.0);
    vec4 factor=mix(texColorX,fragColor,1.0);
    vec4 resultfinal = vec4(0);
    if(blendMode==0){
        resultfinal=(newLayer(texColor,factor)*bright)*texColor.a;
    }
    else if(blendMode==1){
        factor*=bright;
        vec4 c=factor+vec4(1.0)*(1.0-factor.a);
        resultfinal=vec4((texColor.rgb/texColor.a)*c.rgb,1.0)*texColor.a;
    }
    else if(blendMode==2){
        factor*=bright;
        resultfinal=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-factor.rgb)),1.0)*texColor.a;
    }
    _ac_out=mix(texColor,resultfinal,alpha);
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
    color1 = p_color1;
    progressa = p_progressa;
    ktime = p_ktime;
    klength = p_klength;
    kalpha = p_kalpha;
    knum = p_knum;
    scale = p_scale;
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    bright = p_bright;
    alpha = p_alpha;
    angle = degrees(p_angle);
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
