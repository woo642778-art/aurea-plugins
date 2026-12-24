// Point Tunnel - ported to AUREA GLSL from SkSL.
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
vec4 colorfg;
vec4 colorbg;
int EVOTYPE;
float PROGRESS;
float MANUAL_on;
vec2 EVO;
float TUNNEL_LAYERS;
float RING_POINTS;
float POINT_SIZE;
float scale;
vec2 position;
vec2 stretch;
float alpha;
float hardness;
float angle;
int blendMode;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }






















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
float sq(float x){
    return x*x;
}
vec2 AngRep(vec2 uv,float angle){
    vec2 polar=vec2(atan(uv.y,uv.x),length(uv));
    polar.x=mod(polar.x+angle/2.0,angle)-angle/2.0;
    return polar.y*vec2(cos(polar.x),sin(polar.x));
}
float sdCircle(vec2 uv,float r){
    return length(uv)-r;
}
vec3 MixShape(float sd,vec3 fill,vec3 target){
    float blend=sk_smoothstep(0.0,1.0/acScreenSize.y,sd);
    return mix(fill,target,blend);
}
vec2 TunnelPath(float x){
    vec2 offs=vec2(0,0);
    offs.x=(MANUAL_on>0.5)?0.2*(6.2831853071795865*x*(1.0-EVO.x)):0.2*sin(6.2831853071795865*x*0.5)+0.4*sin(6.2831853071795865*x*0.2+0.3);
    offs.y=(MANUAL_on>0.5)?0.3*(6.2831853071795865*x*(1.0-EVO.y)):0.3*cos(6.2831853071795865*x*0.3)+0.2*cos(6.2831853071795865*x*0.1);
    offs*=sk_smoothstep(1.0,4.0,x);
    return offs;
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
        TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
        TanRyu.y*=acLayerSize.y/acLayerSize.x;
        TanRyu/=scale;
        TanRyu*=rot2m((0.0+angle)*0.0174533);
        TanRyu+=vec2((-330.0+position.x),(200.0-position.y))*vec2(-1.0,1.0)/500.0;
        vec2 scaleVec = vec2(0);
        scaleVec=vec2(scale*stretch.x,scale*stretch.y);
        TanRyu/=scaleVec;
        vec4 fragColor = vec4(0);
        vec2 res=iResolution.xy/iResolution.y;
        vec2 uv=TanRyu;
        uv-=res/2.0;
        vec3 color=vec3(0);
        float repAngle=6.2831853071795865/RING_POINTS;
        float pointSize=POINT_SIZE/2.0/iResolution.y;
        float camZ = 0.0;
        if(EVOTYPE==0){
            camZ=PROGRESS;
        }
        else if(EVOTYPE==1){
            camZ=PROGRESS-(acTime*0.5);
        }
        else if(EVOTYPE==2){
            camZ=PROGRESS+(acTime*0.5);
        }
        vec2 camOffs=TunnelPath(camZ);
        {
            int i=1;
            for(int _ac_l1=0; _ac_l1<101; _ac_l1++){
                if(_ac_l1>0){
                    i++;
                }
                if(!(i<=int(TUNNEL_LAYERS)))break;
                {
                    float pz=1.0-(float(i)/TUNNEL_LAYERS);
                    pz-=mod(camZ,4.0/TUNNEL_LAYERS);
                    vec2 offs=TunnelPath(camZ+pz)-camOffs;
                    float ringRad=0.15*(1.0/sq(pz*0.8+0.4));
                    if(abs(length(uv+offs)-ringRad)<pointSize*1.5){
                        vec2 aruv=AngRep(uv+offs,repAngle);
                        float pdist=sdCircle(aruv-vec2(ringRad,0),pointSize);
                        vec3 ptColor=(mod(float(i/2),2.0)==0.0)?vec3(1.0):vec3(1.0);
                        float shade=(1.0-pz);
                        color=MixShape(pdist,ptColor*shade,color);
                    }
                }
            }
        }
        fragColor=vec4(color,1.0);
        const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
        vec4 gradmap = vec4(0);
        float luminance=dot(fragColor.rgb,luminanceWeighting);
        gradmap=mix(colorbg,colorfg,luminance)*fragColor.a;
        vec4 factor=mix(texColorX,gradmap,1.0);
        vec4 resultfinal = vec4(0);
        if(blendMode==0){
            resultfinal=(factor*hardness)*texColor.a;
        }
        else if(blendMode==1){
            factor*=hardness;
            vec4 c=factor+vec4(1.0)*(1.0-factor.a);
            resultfinal=vec4((texColor.rgb/texColor.a)*c.rgb,1.0)*texColor.a;
        }
        else if(blendMode==2){
            factor*=hardness;
            resultfinal=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-factor.rgb)),1.0)*texColor.a;
        }
        _ac_out=mix(texColor,resultfinal,alpha);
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
    colorfg = p_colorfg;
    colorbg = p_colorbg;
    EVOTYPE = int(floor(p_EVOTYPE + 0.5));
    PROGRESS = p_PROGRESS;
    MANUAL_on = p_MANUAL_on;
    EVO = vec2(p_EVOX, p_EVOY);
    TUNNEL_LAYERS = p_TUNNEL_LAYERS;
    RING_POINTS = p_RING_POINTS;
    POINT_SIZE = p_POINT_SIZE;
    scale = p_scale;
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    alpha = p_alpha;
    hardness = p_hardness;
    angle = degrees(p_angle);
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
