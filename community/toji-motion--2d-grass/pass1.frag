// 2D Grass - ported to AUREA GLSL from SkSL.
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
float AMOUNT;
float autop_on;
float PROGRESS;
float SPEED;
float scale;
float angle;
vec2 position;
vec2 stretch;
float alpha;
float hardness;
vec4 color1;
vec4 color2;
int blendMode_ix;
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



















int blendMode_v = 0;
int _ac_blendMode(int k) { if (k == 0) return 0; if (k == 1) return 3; if (k == 2) return 1; return 2; }
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
float acTime = 0.0;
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
vec4 grass(vec2 p,float x){
    float iTime=(autop_on>0.5)?PROGRESS+(acTime*SPEED):PROGRESS;
    float s=mix(0.9,1.4,0.5+sin(x*11.0)*0.2);
    p.x+=sk_pow(1.0+p.y,2.0)*0.1*cos(x*0.5+iTime);
    p.x*=s;
    p.y=(1.0+p.y)*s-1.0;
    float m=1.0-sk_smoothstep(0.0,clamp(1.0-p.y*1.5,0.1,0.9)*1.3*s,sk_pow(abs(p.x)*80.0,2.0)+p.y-0.1);
    return vec4(vec3(1,0.2,0.9),m*sk_smoothstep(-1.0,-0.9,p.y));
}
vec3 backg(vec3 ro,vec3 rd){
    vec3 ground=vec3(0.0,0.0,0.0);
    return ground;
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
        vec2 TanRyu = vec2(0);
        TanRyu=acScreenNorm;
        TanRyu/=scale;
        TanRyu*=rot2m((0.0+angle)*0.0174533);
        TanRyu+=vec2((0.0+position.x),(-30.0+position.y))*vec2(-1.0,1.0)/500.0;
        vec2 scaleVec = vec2(0);
        scaleVec=vec2(scale*stretch.x,scale*stretch.y);
        TanRyu/=scaleVec;
        vec4 fragColor = vec4(0);
        vec3 ct=vec3(0.0,2.0,5.0);
        vec3 cp=vec3(0.0,0.6,0.0);
        vec3 cw=normalize(cp-ct);
        vec3 cu=normalize(cross(cw,vec3(0.0,1.0,0.0)));
        vec3 cv=normalize(cross(cu,cw));
        mat3 rm=mat3(cu,cv,cw);
        vec2 uv=TanRyu*2.0-vec2(1.0);
        vec2 t=uv;
        vec3 ro=cp,rd=rm*vec3(t,-1.3);
        vec3 fcol=backg(ro,rd);
        {
            int i=0;
            for(int _ac_l1=0; _ac_l1<22; _ac_l1++){
                if(_ac_l1>0){
                    i+=1;
                }
                if(!(i<int(AMOUNT)))break;
                {
                    float z=-(float(int(AMOUNT)-i)*0.1+1.0);
                    vec4 pln=vec4(0.0,0.0,-1.0,z);
                    float t=(pln.w-dot(pln.xyz,ro))/dot(pln.xyz,rd);
                    vec2 tc=ro.xy+rd.xy*t;
                    tc.x+=cos(float(i)*3.0)*4.0;
                    float cell=floor(tc.x);
                    tc.x=(tc.x-cell)-0.5;
                    vec4 c=grass(tc,float(i)+cell*10.0);
                    fcol=mix(fcol,c.rgb,step(0.0,t)*c.w);
                }
            }
        }
        fcol=sk_pow(fcol*1.1,vec3(0.8));
        fragColor.rgb=fcol+vec3(0);
        fragColor.a=1.0;
        vec4 factor = vec4(0);
        vec4 factor2 = vec4(0);
        const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
        float luminance=dot(fragColor.rgb,luminanceWeighting);
        vec4 gradmap=mix(color1,color2,luminance)*fragColor.a;
        vec4 gradmap2=mix(vec4(0.0),color2,luminance)*fragColor.a;
        factor=mix(texColorX,gradmap,1.0);
        factor2=mix(texColorX,gradmap2,1.0);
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
            factor2*=hardness;
            resultfinal=(newLayer(texColor,factor2*hardness))*texColor.a;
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
    AMOUNT = p_AMOUNT;
    autop_on = p_autop_on;
    PROGRESS = p_PROGRESS;
    SPEED = p_SPEED;
    scale = p_scale;
    angle = degrees(p_angle);
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    alpha = p_alpha;
    hardness = p_hardness;
    color1 = p_color1;
    color2 = p_color2;
    blendMode_ix = int(floor(p_blendMode_ix + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
