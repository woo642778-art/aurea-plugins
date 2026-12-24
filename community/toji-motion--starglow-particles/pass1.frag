// StarGlow Particles - ported to AUREA GLSL from SkSL.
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
int ryu;
vec2 parallax;
float evo;
float blink;
float seed;
float sizeparticle;
vec2 off;
float AMOUNT;
float scale;
vec2 position;
vec2 stretch;
float bright;
float alpha;
float angle;
int blendMode;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }




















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
vec2 aspect = vec2(0);
vec2 uv = vec2(0);
vec2 pan = vec2(0);
float rand(vec2 co){
    return fract(sin(dot(co.xy,vec2(32.9898,78.233)))*43758.5453);
}
float rand1(float i){
    return rand(vec2(i,i));
}
vec4 star(int n){
    float fn=float(n);
    vec2 p=vec2(sin((rand1((0.14+seed)+float(n))*parallax.x)*evo)*2.0+cos((rand1((0.14+seed)+float(n))*parallax.x)*evo)*2.0,sin((rand1(0.12+seed)+float(n))*parallax.y)*evo)*2.0+cos((rand1((0.12+seed)+float(n))*parallax.x)*evo)*2.0;
    float pf=rand1(fn*0.63)*0.5+0.5;
    p+=pan*pf;
    p=mod(p,4.0);
    p-=vec2(0.5);
    vec3 rgb=vec3(rand1(0.654*fn),rand1(0.953*fn),rand1(0.123*fn));
    float blink=rand1(blink*fn)+0.8;
    float dist=length(uv-p);
    float i = 0.0;
    i=sizeparticle*sk_pow(length(uv-p),-1.2)*pf;
    if(rand1(0.589*fn*sizeparticle)>blink){
        i*=0.5;
    }
    return vec4(rgb*i,1);
}
void _ac_main(){
    if(1==0){
        _ac_out=_ac_tex(acScreenNorm.st);
    }
    else if(1==1){
        vec4 texColor=_ac_tex(acScreenNorm);
        vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
        vec2 TanRyu = vec2(0);
        TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
        TanRyu.y*=acLayerSize.y/acLayerSize.x;
        TanRyu*=rot2m((0.0+angle)*0.0174533);
        if(ryu==0){
            TanRyu/=(scale+0.75);
            TanRyu+=vec2((-800.0+position.x),(500.0+position.y))*vec2(-1.0,1.0)/500.0;
        }
        else if(ryu==1){
            TanRyu/=(scale-0.68);
            TanRyu+=vec2((-700.0+position.x),(300.0+position.y))*vec2(-1.0,1.0)/500.0;
        }
        vec2 scaleVec = vec2(0);
        scaleVec=vec2(scale*stretch.x,scale*stretch.y);
        TanRyu/=scaleVec;
        vec4 fragColor = vec4(0);
        aspect=vec2(acScreenSize.x,acScreenSize.y)/min(acScreenSize.x,acScreenSize.y);
        uv=TanRyu;
        fragColor=vec4(0);
        pan=vec2(off.x,off.y);
        {
            int i=0;
            for(int _ac_l1=0; _ac_l1<52; _ac_l1++){
                if(_ac_l1>0){
                    ++i;
                }
                if(!(i<int(AMOUNT)))break;
                {
                    fragColor+=star(i);
                }
            }
        }
        vec4 factor=mix(texColorX,fragColor,1.0);
        vec4 resultfinal = vec4(0);
        if(blendMode==0){
            resultfinal=(factor*bright)*texColor.a;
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
    ryu = int(floor(p_ryu + 0.5));
    parallax = p_parallax;
    evo = p_evo;
    blink = p_blink;
    seed = p_seed;
    sizeparticle = p_sizeparticle;
    off = p_off;
    AMOUNT = p_AMOUNT;
    scale = p_scale;
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    bright = p_bright;
    alpha = p_alpha;
    angle = degrees(p_angle);
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
