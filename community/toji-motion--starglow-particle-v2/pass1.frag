// StarGlow Particle V2 - ported to AUREA GLSL from SkSL.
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
vec4 sk_i0(vec2 p) { vec4 c = textureLod(getFile(tx_i0), p / vec2(420.0, 189.0), 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 screen;
float time;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
float AMOUNT;
vec4 color1;
vec4 color2;
float autop_on;
float PROGRESS;
float SPEED;
float MBS;
float TS;
float TIMEAMP;
float scale;
float angle;
vec2 position;
vec2 stretch;
float alpha;
float hardness;
int blendMode_ix;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }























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
vec4 _ac_img_i0(vec2 uv) { return vec4(sk_i0(uv)); }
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
vec2 rotatevec2(vec2 vec,float ang){
    return vec2(vec.x*cos(ang)-vec.y*sin(ang),vec.x*sin(ang)+vec.y*cos(ang));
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
        float iTime=(autop_on>0.5)?PROGRESS+(acTime*SPEED):PROGRESS;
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
        vec2 uv=TanRyu;
        float moBlurStrength=MBS/0.01;
        float tangentStrength=TS;
        float texHeight=256.0;
        float timeSpeed=TIMEAMP*0.01;
        float time_=iTime*timeSpeed;
        float timeB=iTime*timeSpeed-0.0002;
        vec3 particles=vec3(0.0);
        vec2 p1 = vec2(0),p2 = vec2(0),t1 = vec2(0),t2 = vec2(0);
        vec2 p1B = vec2(0),p2B = vec2(0),t1B = vec2(0),t2B = vec2(0);
        {
            float i=0.0;
            for(int _ac_l1=0; _ac_l1<17; _ac_l1++){
                if(_ac_l1>0){
                    i+=1.0/AMOUNT;
                }
                if(!(i<1.0))break;
                {
                    time_+=i*16.6516;
                    timeB+=i*16.6516;
                    p1=_ac_img_i0(vec2(i,0.0)+vec2(fract(floor((time_/texHeight)/2.0)*2.0),fract(time_))).xy-vec2(0.5);
                    p2=_ac_img_i0(vec2(i,0.0)+vec2(fract(floor((time_/texHeight)/2.0)*2.0),fract(time_+1.0/texHeight))).xy-vec2(0.5);
                    t1=_ac_img_i0(vec2(i,0.0)+vec2(fract(floor((time_/texHeight)/2.0)*2.0+1.0/texHeight),fract(time_))).xy-vec2(0.5);
                    t2=_ac_img_i0(vec2(i,0.0)+vec2(fract(floor((time_/texHeight)/2.0)*2.0+1.0/texHeight),fract(time_+1.0/texHeight))).xy-vec2(0.5);
                    p1B=_ac_img_i0(vec2(i,0.0)+vec2(fract(floor((timeB/texHeight)/2.0)*2.0),fract(timeB))).xy-vec2(0.5);
                    p2B=_ac_img_i0(vec2(i,0.0)+vec2(fract(floor((timeB/texHeight)/2.0)*2.0),fract(timeB+1.0/texHeight))).xy-vec2(0.5);
                    t1B=_ac_img_i0(vec2(i,0.0)+vec2(fract(floor((timeB/texHeight)/2.0)*2.0+1.0/texHeight),fract(timeB))).xy-vec2(0.5);
                    t2B=_ac_img_i0(vec2(i,0.0)+vec2(fract(floor((timeB/texHeight)/2.0)*2.0+1.0/texHeight),fract(timeB+1.0/texHeight))).xy-vec2(0.5);
                    t1=normalize(p1-t1)*tangentStrength;
                    t2=normalize(p2-t2)*tangentStrength;
                    t1B=normalize(p1B-t1B)*tangentStrength;
                    t2B=normalize(p2B-t2B)*tangentStrength;
                    vec2 p3 = vec2(0),p4 = vec2(0);
                    vec2 p3B = vec2(0),p4B = vec2(0);
                    if(mod(floor(time_*texHeight),2.0)==1.0){
                        p3=mix(p1,p1-t1,fract(time_*texHeight));
                        p4=mix(p2-t2,p2,fract(time_*texHeight));
                    }
                    else {
                        p3=mix(p1,p1+t1,fract(time_*texHeight));
                        p4=mix(p2+t2,p2,fract(time_*texHeight));
                    }
                    if(mod(floor(timeB*texHeight),2.0)==1.0){
                        p3B=mix(p1B,p1B-t1B,fract(timeB*texHeight));
                        p4B=mix(p2B-t2B,p2B,fract(timeB*texHeight));
                    }
                    else {
                        p3B=mix(p1B,p1B+t1B,fract(timeB*texHeight));
                        p4B=mix(p2B+t2B,p2B,fract(timeB*texHeight));
                    }
                    vec2 finPos=uv+mix(p3,p4,sk_smoothstep(0.0,1.0,fract(time_*texHeight)));
                    vec2 finPos2=uv+mix(p3B,p4B,sk_smoothstep(0.0,1.0,fract((timeB)*texHeight)));
                    vec2 finSpeed=finPos2-finPos;
                    finPos+=(_ac_img_i0(vec2(i)).xy-vec2(0.5))*vec2(2.6,1.0);
                    float pSize=1.0+3.0*(_ac_img_i0(vec2(0.0,i)).x);
                    particles+=0.08*(vec3(1.0,1.0,0.0))*vec3(0.18/(pSize*length(finPos)));
                    finPos=rotatevec2(finPos,atan(finSpeed.x/finSpeed.y));
                    finPos.y*=1.0-clamp(length(abs(finSpeed))*moBlurStrength*timeSpeed,0.0,0.8);
                    finPos.y*=1.0-clamp(length(abs(finSpeed))*moBlurStrength*pSize*timeSpeed,0.0,0.8);
                    particles+=(vec3(1.0,1.0,1.0))*vec3(sk_smoothstep(0.03,0.004,pSize*length(finPos)));
                }
            }
        }
        fragColor=vec4(particles,1.0);
        vec4 factor=mix(texColorX,fragColor,1.0);
        const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
        float luminance=dot(fragColor.rgb,luminanceWeighting);
        vec4 gradmap=mix(color1,color2,luminance)*fragColor.a;
        factor=mix(texColorX,gradmap,1.0);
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
    AMOUNT = p_AMOUNT;
    color1 = p_color1;
    color2 = p_color2;
    autop_on = p_autop_on;
    PROGRESS = p_PROGRESS;
    SPEED = p_SPEED;
    MBS = p_MBS;
    TS = p_TS;
    TIMEAMP = p_TIMEAMP;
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
