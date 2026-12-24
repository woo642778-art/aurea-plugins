// Feather Falls - ported to AUREA GLSL from SkSL.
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
float ROTFEATHER;
float scale;
float angle;
vec2 position;
float alpha;
float GRADMAP_on;
vec4 color1;
vec4 color2;
float hardness;
float THICKNESS;
float DENSITY;
float DIRECTION;
float BRANCH;
float SHADELENGTH;
float SMOOTHLESS;
float RAYORIGIN_x;
float RAYORIGIN_y;
float RAYORIGIN_z;
vec2 stretch;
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
mat2 Rot(float a){
    float s=sin(a),c=cos(a);
    return mat2(c,-s,s,c);
}
float Feather(vec2 uv){
    float d=length(uv-vec2(0,clamp(uv.y,-0.3,0.3)));
    float r=mix(0.1,0.01,sk_smoothstep(-0.3,THICKNESS,uv.y));
    float m=sk_smoothstep(0.01,0.0,d-r);
    float side=sign(uv.x);
    float x=0.9*abs(uv.x)/r;
    float wave=(DENSITY-x)*sqrt(x)+(DIRECTION-sqrt(BRANCH-x))*x;
    float y=(uv.y-wave*0.2)*80.0+side;
    float id=floor(y+20.0);
    float n=fract(sin(id*650.2)*795.0);
    float shade=mix(SHADELENGTH,1.0,n);
    float strandLength=mix(SMOOTHLESS,1.0,fract(n*2.0));
    float strand=sk_smoothstep(0.6,0.0,abs(fract(y)-0.5)-0.3);
    strand*=sk_smoothstep(0.3,0.0,x-strandLength);
    d=length(uv-vec2(0,clamp(uv.y,-0.45,0.2)));
    float stem=sk_smoothstep(0.01,0.0,d+uv.y*0.02);
    return max(strand*m*shade,stem);
}
vec3 Transform(vec3 p,float angle){
    p.xz*=Rot(angle);
    p.xy*=Rot(angle*ROTFEATHER);
    return p;
}
vec4 RayTracedFeather(vec3 rayOrigin,vec3 rayDirection,vec3 position,float angle){
    vec4 col=vec4(0);
    float t=dot(position-rayOrigin,rayDirection);
    vec3 p=rayOrigin+rayDirection*t;
    float y=length(position-p);
    if(y<1.0){
        float x=sqrt(1.0-y);
        vec3 pF=rayOrigin+rayDirection*(t-x)-position;
        pF=Transform(pF,angle);
        vec2 uvF=vec2(atan(pF.x,pF.z),pF.y);
        uvF*=vec2(0.25,0.5);
        float f=Feather(uvF);
        vec4 front=vec4(vec3(f),sk_smoothstep(0.0,0.1,f));
        vec3 pB=rayOrigin+rayDirection*(t+x)-position;
        pB=Transform(pB,angle);
        vec2 uvB=vec2(atan(pB.x,pB.z),pB.y);
        uvB*=vec2(0.25,0.5);
        float b=Feather(uvB);
        vec4 back=vec4(vec3(b),sk_smoothstep(0.0,0.1,b));
        col=mix(back,front,front.a);
    }
    return col;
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
        float T=(autop_on>0.5)?PROGRESS+(acTime*SPEED):PROGRESS;
        vec2 TanRyu = vec2(0);
        TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
        TanRyu.y*=acLayerSize.y/acLayerSize.x;
        TanRyu/=scale;
        TanRyu*=rot2m((0.0+angle)*0.0174533);
        TanRyu+=vec2((0.0+position.x),(0.0-position.y))*vec2(-1.0,1.0)/500.0;
        vec2 scaleVec = vec2(0);
        scaleVec=vec2(scale*stretch.x,scale*stretch.y);
        TanRyu/=scaleVec;
        vec4 fragColor = vec4(0);
        vec2 uv=TanRyu;
        vec2 M=iMouse.xy/iResolution.xy;
        vec3 bg=vec3(0.0,0.0,0.0);
        vec4 col=vec4(bg,0);
        vec3 rayOrigin=vec3((vec3(RAYORIGIN_x,RAYORIGIN_y,RAYORIGIN_z).x*0.01),(vec3(RAYORIGIN_x,RAYORIGIN_y,RAYORIGIN_z).y*0.01),(vec3(RAYORIGIN_x,RAYORIGIN_y,RAYORIGIN_z).z*0.01));
        vec3 rayDir=normalize(vec3(uv,1));
        {
            float i=0.0;
            for(int _ac_l1=0; _ac_l1<42; _ac_l1++){
                if(_ac_l1>0){
                    i+=1.0/AMOUNT;
                }
                if(!(i<1.0))break;
                {
                    float x=mix(-8.0,8.0,fract(i+T*0.1))+M.x*i*i;
                    float y=mix(-2.0,2.0,fract(sin(i*324.5)*7864.4))+(M.y*i*i);
                    float z=mix(5.0,0.0,i);
                    float a=T+i*530.35;
                    vec4 feather=RayTracedFeather(rayOrigin,rayDir,vec3(x,y,z),a);
                    feather.rg*=i;
                    feather.b+=i;
                    feather.rgb=mix(bg.rgb,feather.rgb,mix(0.3,1.0,i));
                    feather.rgb=sqrt(feather.rgb);
                    col=mix(col,feather,feather.a);
                }
            }
        }
        col=sk_pow(col,vec4(0.4545));
        fragColor=col;
        vec4 factor=mix(texColorX,fragColor,1.0);
        const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
        float luminance=dot(fragColor.rgb,luminanceWeighting);
        vec4 gradmap=mix(color1,color2,luminance)*fragColor.a;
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
            resultfinal=newLayer(texColor,(factor*hardness))*texColor.a;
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
    autop_on = p_autop_on;
    PROGRESS = p_PROGRESS;
    SPEED = p_SPEED;
    ROTFEATHER = p_ROTFEATHER;
    scale = p_scale;
    angle = degrees(p_angle);
    position = p_position;
    alpha = p_alpha;
    GRADMAP_on = p_GRADMAP_on;
    color1 = p_color1;
    color2 = p_color2;
    hardness = p_hardness;
    THICKNESS = p_THICKNESS;
    DENSITY = p_DENSITY;
    DIRECTION = p_DIRECTION;
    BRANCH = p_BRANCH;
    SHADELENGTH = p_SHADELENGTH;
    SMOOTHLESS = p_SMOOTHLESS;
    RAYORIGIN_x = p_RAYORIGIN_x;
    RAYORIGIN_y = p_RAYORIGIN_y;
    RAYORIGIN_z = p_RAYORIGIN_z;
    stretch = vec2(p_stretchX, p_stretchY);
    blendMode_ix = int(floor(p_blendMode_ix + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
