// Random LightSaber - ported to AUREA GLSL from SkSL.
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
float time;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
vec4 color1;
vec4 color2;
float AMOUNT;
float SPREAD;
float EVO;
float EVO2;
float scale;
float angle;
vec2 position;
vec2 stretch;
float alpha;
float hardness;
int blendMode_ix;
int blendMode_v = 0;
int _ac_blendMode(int k) { if (k == 0) return 0; if (k == 1) return 3; if (k == 2) return 1; return 2; }
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
float acTime = 0.0;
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
float min_dist(vec2 v,vec2 w,vec2 p){
    float t=((p.x-v.x)*(w.x-v.x)+(p.y-v.y)*(w.y-v.y))/((w.x-v.x)*(w.x-v.x)+(w.y-v.y)*(w.y-v.y));
    if(t<0.0)return distance(p,v);
    else if(t>1.0)return distance(p,w);
    vec2 op=v+t*(w-v);
    return distance(p,op);
}
float rand(float _seed){
    return fract(sin(_seed+137.0)*43758.5453);
}
float ll3(vec2 p1,vec2 p2,vec2 uv){
    vec2 plast = vec2(0);
    float mind=1000000.0;
    plast=p1;
    float seed=rand(floor(acTime*40.0));
    for(int i=0; i<2; i++){
        float tt=float(i+1)/3.0;
        vec2 pt=p1+((p2-p1)*tt);
        float a=rand(seed)*3.141592*2.0;
        vec2 pn=pt+vec2(cos(a),sin(a))*rand(seed)/((abs(tt-0.5)+1.0)*90.0);
        float d=min_dist(plast,pn,uv);
        if(d<mind)mind=d;
        plast=pn;
        seed=rand(seed);
    }
    float d=min_dist(plast,p2,uv);
    if(d<mind)return d*3.0;
    else return mind*5.0;
}
float ll2(vec2 p1,vec2 p2,vec2 uv){
    vec2 plast = vec2(0);
    float mind=1000000.0;
    plast=p1;
    float seed=rand(floor(EVO2*15.0));
    {
        int i=0;
        for(int _ac_l1=0; _ac_l1<7; _ac_l1++){
            if(_ac_l1>0){
                i++;
            }
            if(!(i<int(SPREAD)))break;
            {
                float tt=float(i+1)/4.0;
                vec2 pt=p1+((p2-p1)*tt);
                float a=rand(seed)*3.141592*2.0;
                vec2 pn=pt+vec2(cos(a),sin(a))*rand(seed)/((abs(tt-0.5)+1.0)*30.0);
                float d=min_dist(plast,pn,uv);
                if(d<mind)mind=d;
                vec2 pn2=pn+vec2(cos(a),sin(a))*rand(seed)/((abs(tt-0.5)+1.0)*rand(seed)*30.0);
                d=ll3(pn,pn2,uv);
                if(d<mind)mind=d;
                plast=pn;
                seed=rand(seed);
            }
        }
    }
    float d=min_dist(plast,p2,uv);
    if(d<mind)return d*3.0;
    else return mind*3.0;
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
        vec2 iMouse=vec2(0.5,0.5);
        float iTime=acTime;
        vec2 TanRyu = vec2(0);
        TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
        TanRyu.y*=acLayerSize.y/acLayerSize.x;
        TanRyu/=scale;
        TanRyu*=rot2m((0.0+angle)*0.0174533);
        TanRyu+=vec2((-250.0+position.x),(140.0-position.y))*vec2(-1.0,1.0)/500.0;
        vec2 scaleVec = vec2(0);
        scaleVec=vec2(scale*stretch.x,scale*stretch.y);
        TanRyu/=scaleVec;
        vec4 fragColor = vec4(0);
        vec2 uv=TanRyu;
        vec2 p1=vec2(0.1,0.3),plast = vec2(0),p2=vec2(0.9,0.3);
        float mind=1000000.0;
        plast=p1;
        float seed=rand(floor(EVO*10.0));
        {
            int i=0;
            for(int _ac_l2=0; _ac_l2<22; _ac_l2++){
                if(_ac_l2>0){
                    i++;
                }
                if(!(i<int(AMOUNT)))break;
                {
                    float tt=float(i+1)/15.0;
                    vec2 pt=p1+((p2-p1)*tt);
                    float a=rand(seed)*3.141592*2.0;
                    vec2 pn=pt+vec2(cos(a),sin(a))*rand(seed)/((abs(tt-0.5)+1.0)*9.0);
                    float d=min_dist(plast,pn,uv);
                    if(d<mind)mind=d;
                    vec2 pn2=pn+vec2(cos(a),sin(a))*rand(seed)/((abs(tt-0.5)+1.0)*rand(seed)*6.0);
                    d=ll2(pn,pn2,uv);
                    if(d<mind)mind=d;
                    plast=pn;
                    seed=rand(seed);
                }
            }
        }
        float d=min_dist(plast,p2,uv);
        if(d<mind)mind=d;
        mind*=10.0;
        mind+=1.0;
        mind=1.0/(mind*mind*mind*mind);
        fragColor=vec4(1.0,1.0,1.0,1.0)*mind;
        fragColor.r*=mind;
        fragColor.g*=mind;
        const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
        vec4 gradmap = vec4(0);
        float luminance=dot(fragColor.rgb,luminanceWeighting);
        gradmap=mix(color1,color2,luminance)*fragColor.a;
        vec4 factor=mix(texColorX,gradmap,1.0);
        vec4 resultfinal = vec4(0);
        if(blendMode_v==0){
            resultfinal=(factor*hardness)*texColor.a;
        }
        else if(blendMode_v==1){
            factor*=hardness;
            vec4 c=factor+vec4(1.0)*(1.0-factor.a);
            resultfinal=vec4((texColor.rgb/texColor.a)*c.rgb,1.0)*texColor.a;
        }
        else if(blendMode_v==2){
            factor*=hardness;
            resultfinal=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-factor.rgb)),1.0)*texColor.a;
        }
        else if(blendMode_v==3){
            factor*=hardness;
            resultfinal=(newLayer(texColor,factor)*hardness)*texColor.a;
        }
        _ac_out=mix(texColor,resultfinal,alpha)*texColor.a;
    }
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    acTime = time;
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
    blendMode_v = _ac_blendMode(blendMode_ix);
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    time = aurea.time.x;
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    color1 = p_color1;
    color2 = p_color2;
    AMOUNT = p_AMOUNT;
    SPREAD = p_SPREAD;
    EVO = p_EVO;
    EVO2 = p_EVO2;
    scale = p_scale;
    angle = degrees(p_angle);
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    alpha = p_alpha;
    hardness = p_hardness;
    blendMode_ix = int(floor(p_blendMode_ix + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
