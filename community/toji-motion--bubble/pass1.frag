// Bubble - ported to AUREA GLSL from SkSL.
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
float autop_on;
float PROGRESS;
float SPEED;
float B1_on;
float B2_on;
float B3_on;
float B4_on;
float B5_on;
float B6_on;
float scale;
float angle;
vec2 position;
vec2 stretch;
float alpha;
float hardness;
int blendMode;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }






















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
vec2 uv = vec2(0);
vec2 hash2a(vec2 x,float anim){
    float r=523.0*sin(dot(x,vec2(53.3158,43.6143)));
    float xa1=fract(anim);
    float xb1=anim-xa1;
    anim+=0.5;
    float xa2=fract(anim);
    float xb2=anim-xa2;
    vec2 z1=vec2(fract(15.32354*(r+xb1)),fract(17.25865*(r+xb1)));
    r=r+1.0;
    vec2 z2=vec2(fract(15.32354*(r+xb1)),fract(17.25865*(r+xb1)));
    r=r+1.0;
    vec2 z3=vec2(fract(15.32354*(r+xb2)),fract(17.25865*(r+xb2)));
    r=r+1.0;
    vec2 z4=vec2(fract(15.32354*(r+xb2)),fract(17.25865*(r+xb2)));
    return (mix(z1,z2,xa1)+mix(z3,z4,xa2))*0.5;
}
float hashNull(vec2 x){
    float r=fract(523.0*sin(dot(x,vec2(53.3158,43.6143))));
    return r;
}
vec4 NC0=vec4(0.0,157.0,113.0,270.0);
vec4 NC1=vec4(1.0,158.0,114.0,271.0);
vec4 hash4(vec4 n){
    return fract(sin(n)*753.5453123);
}
vec2 hash2(vec2 n){
    return fract(sin(n)*753.5453123);
}
float noise2(vec2 x){
    vec2 p=floor(x);
    vec2 f=fract(x);
    f=f*f*(3.0-2.0*f);
    float n=p.x+p.y*157.0;
    vec2 s1=mix(hash2(vec2(n)+NC0.xy),hash2(vec2(n)+NC1.xy),vec2(f.x));
    return mix(s1.x,s1.y,f.y);
}
float noise3(vec3 x){
    vec3 p=floor(x);
    vec3 f=fract(x);
    f=f*f*(3.0-2.0*f);
    float n=p.x+dot(p.yz,vec2(157.0,113.0));
    vec4 s1=mix(hash4(vec4(n)+NC0),hash4(vec4(n)+NC1),vec4(f.x));
    return mix(mix(s1.x,s1.y,f.y),mix(s1.z,s1.w,f.y),f.z);
}
vec4 booble(vec2 te,vec2 pos,float numCells){
    float d=dot(te,te);
    vec2 te1=te+(pos-vec2(0.5,0.5))*0.4/numCells;
    vec2 te2=-te1;
    float zb1=max(sk_pow(noise2(te2*1000.11*d),10.0),0.01);
    float zb2=noise2(te1*1000.11*d);
    float zb3=noise2(te1*200.11*d);
    float zb4=noise2(te1*200.11*d+vec2(20.0));
    vec4 colorb=vec4(1.0);
    colorb.xyz=colorb.xyz*(0.7+noise2(te1*1000.11*d)*0.3);
    zb2=max(sk_pow(zb2,20.1),0.01);
    colorb.xyz=colorb.xyz*(zb2*1.9);
    vec4 color=vec4(noise2(te2*10.8),noise2(te2*9.5+vec2(15.0,15.0)),noise2(te2*11.2+vec2(12.0,12.0)),1.0);
    color=mix(color,vec4(1.0),noise2(te2*20.5+vec2(200.0,200.0)));
    color.xyz=color.xyz*(0.7+noise2(te2*1000.11*d)*0.3);
    color.xyz=color.xyz*(0.2+zb1*1.9);
    float r1=max(min((0.033-min(0.04,d))*100.0/sqrt(numCells),1.0),-1.6);
    float d2=(0.06-min(0.06,d))*10.0;
    d=(0.04-min(0.04,d))*10.0;
    color.xyz=color.xyz+colorb.xyz*d*1.5;
    float f1=min(d*10.0,0.5-d)*2.2;
    f1=sk_pow(f1,4.0);
    float f2=min(min(d*4.1,0.9-d)*2.0*r1,1.0);
    float f3=min(d2*2.0,0.7-d2)*2.2;
    f3=sk_pow(f3,4.0);
    return vec4(color*max(min(f1+f2,1.0),-0.5)+vec4(zb3)*f3-vec4(zb4)*(f2*0.5+f1)*0.5);
}
vec4 Cells(vec2 p,vec2 move,in float numCells,in float count,float blur){
    vec2 inp=p+move;
    inp*=numCells;
    float d=1.0;
    vec2 te = vec2(0);
    vec2 pos = vec2(0);
    for(int xo=-1; xo<=1; xo++){
        for(int yo=-1; yo<=1; yo++){
            vec2 tp=floor(inp)+vec2(xo,yo);
            vec2 rr=mod(tp,numCells);
            float iTimee=(autop_on>0.5)?PROGRESS+(acTime*SPEED):PROGRESS;
            tp=tp+(hash2a(rr,iTimee*0.1)+hash2a(rr,iTimee*0.1+0.25))*0.5;
            vec2 l=inp-tp;
            float dr=dot(l,l);
            if(hashNull(rr)>count)if(d>dr){
                d=dr;
                pos=tp;
            }
        }
    }
    if(d>=0.06)return vec4(0.0);
    te=inp-pos;
    if(d<0.04)uv=uv+te*(d)*2.0;
    if(blur>0.0001){
        vec4 c=vec4(0.0);
        for(float x=-1.0; x<1.0; x+=0.5){
            for(float y=-1.0; y<1.0; y+=0.5){
                c+=booble(te+vec2(x,y)*blur,p,numCells);
            }
        }
        return c*0.05;
    }
    return booble(te,p,numCells);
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
        TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
        TanRyu.y*=acLayerSize.y/acLayerSize.x;
        TanRyu/=scale;
        TanRyu*=rot2m((0.0+angle)*0.0174533);
        TanRyu+=vec2((0.0+position.x),(0.0+position.y))*vec2(-1.0,1.0)/500.0;
        vec2 scaleVec = vec2(0);
        scaleVec=vec2(scale*stretch.x,scale*stretch.y);
        TanRyu/=scaleVec;
        vec4 fragColor = vec4(0);
        uv=TanRyu;
        float iTime=(autop_on>0.5)?PROGRESS+(acTime*SPEED):PROGRESS;
        vec2 l1=vec2(iTime*0.02,iTime*0.02);
        vec2 l2=vec2(-iTime*0.01,iTime*0.007);
        vec2 l3=vec2(0.0,iTime*0.01);
        vec4 e=vec4(0.0);
        vec4 cr1 = vec4(0);
        vec4 cr2 = vec4(0);
        vec4 cr3 = vec4(0);
        vec4 cr4 = vec4(0);
        vec4 cr5 = vec4(0);
        vec4 cr6 = vec4(0);
        if((B1_on>0.5)){
            cr1=Cells(uv,vec2(20.2449,93.78)+l1,2.0,0.5,0.005);
        }
        if((B2_on>0.5)){
            cr2=Cells(uv,vec2(0.0,0.0),3.0,0.5,0.003);
        }
        if((B3_on>0.5)){
            cr3=Cells(uv,vec2(230.79,193.2)+l2,4.0,0.5,0.0);
        }
        if((B4_on>0.5)){
            cr4=Cells(uv,vec2(200.19,393.2)+l3,7.0,0.8,0.01);
        }
        if((B5_on>0.5)){
            cr5=Cells(uv,vec2(10.3245,233.645)+l3,9.2,0.9,0.02);
        }
        if((B6_on>0.5)){
            cr6=Cells(uv,vec2(10.3245,233.645)+l3,14.2,0.95,0.05);
        }
        if((B1_on>0.5)){
            e=max(e-vec4(dot(cr1,cr1))*0.1,0.0)+cr1*1.8;
        }
        if((B2_on>0.5)){
            e=max(e-vec4(dot(cr2,cr2))*0.1,0.0)+cr2*1.4;
        }
        if((B3_on>0.5)){
            e=max(e-vec4(dot(cr3,cr3))*0.1,0.0)+cr3*1.1;
        }
        if((B4_on>0.5)){
            e=max(e-vec4(dot(cr4,cr4))*0.1,0.0)+cr4*1.3;
        }
        if((B5_on>0.5)){
            e=max(e-vec4(dot(cr5,cr5))*0.1,0.0)+cr5*1.6;
        }
        if((B6_on>0.5)){
            e=max(e-vec4(dot(cr6,cr6))*0.1,0.0)+cr6*1.6;
        }
        fragColor=e;
        vec4 factor=mix(texColorX,fragColor,1.0);
        vec4 resultfinal = vec4(0);
        if(blendMode==0){
            resultfinal=(factor*hardness)*texColor.a;
        }
        else if(blendMode==1){
            factor*=hardness;
            resultfinal=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-factor.rgb)),1.0)*texColor.a;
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
    autop_on = p_autop_on;
    PROGRESS = p_PROGRESS;
    SPEED = p_SPEED;
    B1_on = p_B1_on;
    B2_on = p_B2_on;
    B3_on = p_B3_on;
    B4_on = p_B4_on;
    B5_on = p_B5_on;
    B6_on = p_B6_on;
    scale = p_scale;
    angle = degrees(p_angle);
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    alpha = p_alpha;
    hardness = p_hardness;
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
