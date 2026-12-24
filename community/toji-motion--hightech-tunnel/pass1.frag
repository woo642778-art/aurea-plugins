// HighTech Tunnel - ported to AUREA GLSL from SkSL.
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
float MAX_RAY_STEPS;
float MENGER_ITERATIONS;
float xxx_x;
float xxx_y;
float xxx_z;
float yyy_x;
float yyy_y;
float yyy_z;
float zzz_x;
float zzz_y;
float zzz_z;
float www_x;
float www_y;
float www_z;
float scale;
float angle;
vec2 position;
vec2 stretch;
float alpha;
float hardness;
float GRADMAP_on;
vec4 color1;
vec4 color2;
int blendMode_ix;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }






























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
const float RAY_STOP_TRESHOLD=0.0001;
float maxcomp(vec2 v){
    return max(v.x,v.y);
}
float sdCross(vec3 p){
    p=abs(p);
    vec3 d=vec3(max(p.x,p.y),max(p.y,p.z),max(p.z,p.x));
    return min(d.x,min(d.y,d.z))-(1.0/3.0);
}
float sdCrossRep(vec3 p){
    vec3 q=mod(p+1.0,2.0)-1.0;
    return sdCross(q);
}
float sdCrossRepScale(vec3 p,float s){
    return sdCrossRep(p*s)/s;
}
float scene(vec3 p){
    float scale=1.0;
    float dist=0.0;
    {
        int i=0;
        for(int _ac_l1=0; _ac_l1<7; _ac_l1++){
            if(_ac_l1>0){
                i++;
            }
            if(!(i<int(MENGER_ITERATIONS)))break;
            {
                dist=max(dist,-sdCrossRepScale(p,scale));
                scale*=3.0;
            }
        }
    }
    return dist;
}
vec3 hsv2rgb(vec3 c){
    vec4 K=vec4(1.0,2.0/3.0,1.0/3.0,3.0);
    vec3 p=abs(fract(c.xxx+K.xyz)*6.0-K.www);
    return c.z*mix(K.xxx,clamp(p-K.xxx,0.0,1.0),c.y);
}
vec4 colorize(float c){
    float hue=mix(0.6,1.15,min(c*1.2-0.05,1.0));
    float sat=1.0-sk_pow(c,4.0);
    float lum=c;
    vec3 hsv=vec3(hue,sat,lum);
    vec3 rgb=hsv2rgb(hsv);
    return vec4(rgb,1.0);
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
        TanRyu+=vec2((0.0+position.x),(0.0+position.y))*vec2(-1.0,1.0)/500.0;
        vec2 scaleVec = vec2(0);
        scaleVec=vec2(scale*stretch.x,scale*stretch.y);
        TanRyu/=scaleVec;
        vec4 fragColor = vec4(0);
        vec2 screenPos=TanRyu;
        vec2 mousePos=iMouse.xy/iResolution.xy*2.0-1.0;
        vec3 cameraPos=vec3(vec3(xxx_x,xxx_y,xxx_z).x*0.01,vec3(xxx_x,xxx_y,xxx_z).y*0.01,vec3(xxx_x,xxx_y,xxx_z).z*0.01);
        vec3 cameraDir=vec3(vec3(yyy_x,yyy_y,yyy_z).x*0.01,vec3(yyy_x,yyy_y,yyy_z).y*0.01,vec3(yyy_x,yyy_y,yyy_z).z*0.01);
        vec3 cameraPlaneU=vec3(vec3(zzz_x,zzz_y,zzz_z).x*0.01,vec3(zzz_x,zzz_y,zzz_z).y*0.01,vec3(zzz_x,zzz_y,zzz_z).z*0.01);
        vec3 cameraPlaneV=vec3(vec3(www_x,www_y,www_z).x*0.01,vec3(www_x,www_y,www_z).y*0.01,vec3(www_x,www_y,www_z).z*0.01)*(iResolution.y/iResolution.x);
        vec3 rayPos=cameraPos;
        vec3 rayDir=cameraDir+screenPos.x*cameraPlaneU+screenPos.y*cameraPlaneV;
        rayDir=normalize(rayDir);
        float dist=scene(rayPos);
        int stepsTaken = 0;
        {
            int i=0;
            for(int _ac_l2=0; _ac_l2<72; _ac_l2++){
                if(_ac_l2>0){
                    i++;
                }
                if(!(i<int(MAX_RAY_STEPS)))break;
                {
                    if(dist<RAY_STOP_TRESHOLD){
                        continue;
                    }
                    rayPos+=rayDir*dist;
                    dist=scene(rayPos);
                    stepsTaken=i;
                }
            }
        }
        vec4 color=colorize(sk_pow(float(stepsTaken)/MAX_RAY_STEPS,0.9));
        fragColor=color;
        vec4 factor=mix(texColorX,fragColor,1.0);
        const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
        vec4 gradmap = vec4(0);
        float luminance=dot(fragColor.rgb,luminanceWeighting);
        gradmap=mix(color1,color2,luminance)*fragColor.a;
        if((GRADMAP_on>0.5)){
            factor=mix(texColorX,gradmap,1.0);
        }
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
    MAX_RAY_STEPS = p_MAX_RAY_STEPS;
    MENGER_ITERATIONS = p_MENGER_ITERATIONS;
    xxx_x = p_xxx_x;
    xxx_y = p_xxx_y;
    xxx_z = p_xxx_z;
    yyy_x = p_yyy_x;
    yyy_y = p_yyy_y;
    yyy_z = p_yyy_z;
    zzz_x = p_zzz_x;
    zzz_y = p_zzz_y;
    zzz_z = p_zzz_z;
    www_x = p_www_x;
    www_y = p_www_y;
    www_z = p_www_z;
    scale = p_scale;
    angle = degrees(p_angle);
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    alpha = p_alpha;
    hardness = p_hardness;
    GRADMAP_on = p_GRADMAP_on;
    color1 = p_color1;
    color2 = p_color2;
    blendMode_ix = int(floor(p_blendMode_ix + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
