// Rocks Terrain - ported to AUREA GLSL from SkSL.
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
vec4 sk_i0(vec2 p) { vec4 c = textureLod(getFile(tx_i0), p / vec2(375.0, 176.0), 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 sk_i1(vec2 p) { vec4 c = textureLod(getFile(tx_i1), p / vec2(300.0, 135.0), 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 sk_i2(vec2 p) { vec4 c = textureLod(getFile(tx_i2), p / vec2(338.0, 202.0), 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 sk_i3(vec2 p) { vec4 c = textureLod(getFile(tx_i3), p / vec2(338.0, 202.0), 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 sk_i4(vec2 p) { vec4 c = textureLod(getFile(tx_i4), p / vec2(338.0, 202.0), 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 sk_i5(vec2 p) { vec4 c = textureLod(getFile(tx_i5), p / vec2(450.0, 202.0), 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 screen;
float time;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
int typeX;
int EVO;
float scale;
float XXA;
float PROGRESS;
float XXD;
float XXE;
float XXG;
float A1;
float angle;
float ORIENT_x;
float ORIENT_y;
float ORIENT_z;
vec4 color1;
float GGG_on;
float hardness;
float XXB;
vec2 position;
vec2 stretch;
float alpha;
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
vec4 _ac_img_i0(vec2 uv) { return vec4(sk_i0(uv)); }
vec4 _ac_img_i1(vec2 uv) { return vec4(sk_i1(uv)); }
vec4 _ac_img_i2(vec2 uv) { return vec4(sk_i2(uv)); }
vec4 _ac_img_i3(vec2 uv) { return vec4(sk_i3(uv)); }
vec4 _ac_img_i4(vec2 uv) { return vec4(sk_i4(uv)); }
vec4 _ac_img_i5(vec2 uv) { return vec4(sk_i5(uv)); }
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
vec3 hsv2rgb(vec3 c){
    vec4 K=vec4(1.0,2.0/3.0,1.0/3.0,3.0);
    vec3 p=abs(fract(c.xxx+K.xyz)*6.0-K.www);
    return c.z*mix(K.xxx,clamp(p-K.xxx,0.0,1.0),c.y);
}
vec3 rgb2hsv(vec3 c){
    vec4 K=vec4(0.0,-1.0/3.0,2.0/3.0,-1.0);
    vec4 p=mix(vec4(c.bg,K.wz),vec4(c.gb,K.xy),step(c.b,c.g));
    vec4 q=mix(vec4(p.xyw,c.r),vec4(c.r,p.yzx),step(p.x,c.r));
    float d=q.x-min(q.w,q.y);
    float e=1.0e-10;
    return vec3(abs(q.z+(q.w-q.y)/(6.0*d+e)),d/(q.x+e),q.x);
}
float getGrey(vec3 p){
    return p.x*0.299+p.y*0.587+p.z*0.114;
}
float greyScale(in vec3 col){
    return dot(col,vec3(0.2126,0.7152,0.0722));
}
mat2 rot2(float a){
    float c=cos(a),s=sin(a);
    return mat2(c,-s,s,c);
}
vec3 hash33(vec3 p){
    float n=sin(dot(p,vec3(7,157,113)));
    return fract(vec3(2097152,262144,32768)*n);
}
vec3 tex3D_u_noisex1(in vec3 p,in vec3 n){
    n=max((abs(n)-0.2)*7.0,0.001);
    n/=(n.x+n.y+n.z);
    p=(_ac_img_i0(p.yz)*n.x+_ac_img_i0(p.zx)*n.y+_ac_img_i0(p.xy)*n.z).xyz;
    return p*p;
}
vec3 tex3D_u_noisex2(in vec3 p,in vec3 n){
    n=max((abs(n)-0.2)*7.0,0.001);
    n/=(n.x+n.y+n.z);
    p=(_ac_img_i1(p.yz)*n.x+_ac_img_i1(p.zx)*n.y+_ac_img_i1(p.xy)*n.z).xyz;
    return p*p;
}
vec3 tex3D_u_noisex3(in vec3 p,in vec3 n){
    n=max((abs(n)-0.2)*7.0,0.001);
    n/=(n.x+n.y+n.z);
    p=(_ac_img_i2(p.yz)*n.x+_ac_img_i2(p.zx)*n.y+_ac_img_i2(p.xy)*n.z).xyz;
    return p*p;
}
vec3 tex3D_u_noisex4(in vec3 p,in vec3 n){
    n=max((abs(n)-0.2)*7.0,0.001);
    n/=(n.x+n.y+n.z);
    p=(_ac_img_i3(p.yz)*n.x+_ac_img_i3(p.zx)*n.y+_ac_img_i3(p.xy)*n.z).xyz;
    return p*p;
}
vec3 tex3D_u_noisex5(in vec3 p,in vec3 n){
    n=max((abs(n)-0.2)*7.0,0.001);
    n/=(n.x+n.y+n.z);
    p=(_ac_img_i4(p.yz)*n.x+_ac_img_i4(p.zx)*n.y+_ac_img_i4(p.xy)*n.z).xyz;
    return p*p;
}
vec3 tex3D_u_noisex6(in vec3 p,in vec3 n){
    n=max((abs(n)-0.2)*7.0,0.001);
    n/=(n.x+n.y+n.z);
    p=(_ac_img_i5(p.yz)*n.x+_ac_img_i5(p.zx)*n.y+_ac_img_i5(p.xy)*n.z).xyz;
    return p*p;
}
vec3 tri(in vec3 x){
    return abs(x-floor(x)-0.5);
}
vec3 triSmooth(in vec3 x){
    return cos(x*6.2831853)*0.25+0.25;
}
float surfFunc(in vec3 p){
    float n=dot(tri(p*0.15+tri(p.yzx*0.075)),vec3(0.444));
    p=p*1.5773;
    p.yz=vec2(p.y+p.z,p.z-p.y)*0.866;
    p.xz=vec2(p.x+p.z,p.z-p.x)*0.866;
    n+=dot(tri(p*0.225+tri(p.yzx*0.1125)),vec3(0.222));
    return abs(n-0.5)*1.9+(1.0-abs(sin(n*9.0)))*0.05;
}
vec2 path(in float z){
    float s=sin(z/36.0)*cos(z/18.0);
    return vec2(0.0,0.0);
}
float map(vec3 p){
    return p.y-surfFunc(p)*XXA;
}
vec3 doBumpMap_u_noisex1(in vec3 p,in vec3 nor,float bumpfactor){
    const float eps=0.001;
    vec3 grad=vec3(getGrey(tex3D_u_noisex1(vec3(p.x-eps,p.y,p.z),nor)),getGrey(tex3D_u_noisex1(vec3(p.x,p.y-eps,p.z),nor)),getGrey(tex3D_u_noisex1(vec3(p.x,p.y,p.z-eps),nor)));
    grad=(grad-getGrey(tex3D_u_noisex1(p,nor)))/eps;
    grad-=nor*dot(nor,grad);
    return normalize(nor+grad*bumpfactor);
}
vec3 doBumpMap_u_noisex2(in vec3 p,in vec3 nor,float bumpfactor){
    const float eps=0.001;
    vec3 grad=vec3(getGrey(tex3D_u_noisex2(vec3(p.x-eps,p.y,p.z),nor)),getGrey(tex3D_u_noisex2(vec3(p.x,p.y-eps,p.z),nor)),getGrey(tex3D_u_noisex2(vec3(p.x,p.y,p.z-eps),nor)));
    grad=(grad-getGrey(tex3D_u_noisex2(p,nor)))/eps;
    grad-=nor*dot(nor,grad);
    return normalize(nor+grad*bumpfactor);
}
vec3 doBumpMap_u_noisex3(in vec3 p,in vec3 nor,float bumpfactor){
    const float eps=0.001;
    vec3 grad=vec3(getGrey(tex3D_u_noisex3(vec3(p.x-eps,p.y,p.z),nor)),getGrey(tex3D_u_noisex3(vec3(p.x,p.y-eps,p.z),nor)),getGrey(tex3D_u_noisex3(vec3(p.x,p.y,p.z-eps),nor)));
    grad=(grad-getGrey(tex3D_u_noisex3(p,nor)))/eps;
    grad-=nor*dot(nor,grad);
    return normalize(nor+grad*bumpfactor);
}
vec3 doBumpMap_u_noisex4(in vec3 p,in vec3 nor,float bumpfactor){
    const float eps=0.001;
    vec3 grad=vec3(getGrey(tex3D_u_noisex4(vec3(p.x-eps,p.y,p.z),nor)),getGrey(tex3D_u_noisex4(vec3(p.x,p.y-eps,p.z),nor)),getGrey(tex3D_u_noisex4(vec3(p.x,p.y,p.z-eps),nor)));
    grad=(grad-getGrey(tex3D_u_noisex4(p,nor)))/eps;
    grad-=nor*dot(nor,grad);
    return normalize(nor+grad*bumpfactor);
}
vec3 doBumpMap_u_noisex5(in vec3 p,in vec3 nor,float bumpfactor){
    const float eps=0.001;
    vec3 grad=vec3(getGrey(tex3D_u_noisex5(vec3(p.x-eps,p.y,p.z),nor)),getGrey(tex3D_u_noisex5(vec3(p.x,p.y-eps,p.z),nor)),getGrey(tex3D_u_noisex5(vec3(p.x,p.y,p.z-eps),nor)));
    grad=(grad-getGrey(tex3D_u_noisex5(p,nor)))/eps;
    grad-=nor*dot(nor,grad);
    return normalize(nor+grad*bumpfactor);
}
vec3 doBumpMap_u_noisex6(in vec3 p,in vec3 nor,float bumpfactor){
    const float eps=0.001;
    vec3 grad=vec3(getGrey(tex3D_u_noisex6(vec3(p.x-eps,p.y,p.z),nor)),getGrey(tex3D_u_noisex6(vec3(p.x,p.y-eps,p.z),nor)),getGrey(tex3D_u_noisex6(vec3(p.x,p.y,p.z-eps),nor)));
    grad=(grad-getGrey(tex3D_u_noisex6(p,nor)))/eps;
    grad-=nor*dot(nor,grad);
    return normalize(nor+grad*bumpfactor);
}
vec3 getNormal(in vec3 p){
    vec2 e=vec2(0.5773,-0.5773)*0.001;
    return normalize(e.xyy*map(p+e.xyy)+e.yyx*map(p+e.yyx)+e.yxy*map(p+e.yxy)+e.xxx*map(p+e.xxx));
}
float calculateAO(vec3 p,vec3 n){
    const float AO_SAMPLES=5.0;
    float r=0.0,w=1.0,d = 0.0;
    for(float i=1.0; i<AO_SAMPLES+1.1; i++){
        d=i/AO_SAMPLES;
        r+=w*(d-map(p+n*d));
        w*=XXB;
    }
    return 1.0-clamp(r,0.0,1.0);
}
float curve(in vec3 p,in float w){
    vec2 e=vec2(-1.0,1.0)*w;
    float t1=map(p+e.yxx),t2=map(p+e.xxy);
    float t3=map(p+e.xyx),t4=map(p+e.yyy);
    return 0.125/(w*w)*(t1+t2+t3+t4-4.0*map(p));
}
vec3 blackbodyPalette(float t){
    t*=3200.0;
    float cx=(0.860117757+1.54118254e-4*t+1.28641212e-7*t*t)/(1.0+8.42420235e-4*t+7.08145163e-7*t*t);
    float cy=(0.317398726+4.22806245e-5*t+4.20481691e-8*t*t)/(1.0-2.89741816e-5*t+1.61456053e-7*t*t);
    float d=(2.0*cx-8.0*cy+4.0);
    vec3 XYZ=vec3(3.0*cx/d,2.0*cy/d,1.0-(3.0*cx+2.0*cy)/d);
    vec3 RGB=((vec3(1.0,1.0,1.0)*hardness)*vec3(1.0/XYZ.y*XYZ.x,1.0,1.0/XYZ.y*XYZ.z));
    return max(RGB,0.0)*sk_pow(t*0.0004,4.0);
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
        TanRyu*=rot2m((180.0+angle)*0.0174533);
        TanRyu+=vec2((0.0+position.x),(0.0+position.y))*vec2(-1.0,1.0)/500.0;
        vec2 scaleVec = vec2(0);
        scaleVec=vec2(scale*stretch.x,scale*stretch.y);
        TanRyu/=scaleVec;
        vec4 fragColor = vec4(0);
        vec2 uv=TanRyu;
        float XD = 0.0;
        if(EVO==0){
            XD=PROGRESS;
        }
        else if(EVO==1){
            XD=PROGRESS+acTime;
        }
        else if(EVO==2){
            XD=PROGRESS-acTime;
        }
        vec3 lookAt=vec3(XXD,XXE,XD);
        vec3 camPos=lookAt+vec3(0.0,XXG,-0.5);
        vec3 lp=camPos+vec3(vec3(ORIENT_x,ORIENT_y,ORIENT_z).x/100.0,vec3(ORIENT_x,ORIENT_y,ORIENT_z).y/100.0,vec3(ORIENT_x,ORIENT_y,ORIENT_z).z/100.0);
        vec3 lp2=camPos+vec3(0.0,0.5,9.0);
        lookAt.xz*=rot2m(A1*0.0174533);
        lookAt.xy+=path(lookAt.z);
        camPos.xy+=path(camPos.z);
        lp.xy+=path(lp.z);
        lp2.xy+=path(lp2.z);
        float FOV=3.14159265358979/3.0;
        vec3 forward=normalize(lookAt-camPos);
        vec3 right=normalize(vec3(forward.z,0.0,-forward.x));
        vec3 up=cross(forward,right);
        vec3 rd=normalize(forward+FOV*uv.x*right+FOV*uv.y*up);
        rd.xy*=rot2(path(lookAt.z).x/32.0);
        float t=0.0,dt = 0.0;
        for(int i=0; i<128; i++){
            dt=map(camPos+rd*t);
            if(abs(dt)<0.001*(1.0+t*0.125)||t>40.0)break;
            t+=dt*0.7;
        }
        t=min(t,40.0);
        vec3 sceneCol=vec3(0.0);
        if(t<40.0001){
            vec3 sp=camPos+rd*t;
            vec3 sn=getNormal(sp);
            const float tSize0=1.0/3.0;
            if(typeX==0){
                sn=doBumpMap_u_noisex1(sp*tSize0,sn,0.04);
            }
            else if(typeX==1){
                sn=doBumpMap_u_noisex2(sp*tSize0,sn,0.04);
            }
            else if(typeX==2){
                sn=doBumpMap_u_noisex3(sp*tSize0,sn,0.04);
            }
            else if(typeX==3){
                sn=doBumpMap_u_noisex4(sp*tSize0,sn,0.04);
            }
            else if(typeX==4){
                sn=doBumpMap_u_noisex5(sp*tSize0,sn,0.04);
            }
            else if(typeX==5){
                sn=doBumpMap_u_noisex6(sp*tSize0,sn,0.04);
            }
            vec3 texCol = vec3(0);
            if(typeX==0){
                texCol=tex3D_u_noisex1(sp*tSize0,sn);
            }
            else if(typeX==1){
                texCol=tex3D_u_noisex2(sp*tSize0,sn);
            }
            else if(typeX==2){
                texCol=tex3D_u_noisex3(sp*tSize0,sn);
            }
            else if(typeX==3){
                texCol=tex3D_u_noisex4(sp*tSize0,sn);
            }
            else if(typeX==4){
                texCol=tex3D_u_noisex5(sp*tSize0,sn);
            }
            else if(typeX==5){
                texCol=tex3D_u_noisex6(sp*tSize0,sn);
            }
            float ao=calculateAO(sp,sn);
            vec3 ld=lp-sp;
            vec3 ld2=lp2-sp;
            float lDist=max(length(ld),0.001);
            float lDist2=max(length(ld2),0.001);
            ld/=lDist;
            ld2/=lDist2;
            float atten=1.0/(1.0+lDist*lDist*0.075);
            float atten2=1.0/(1.0+lDist2*lDist2*0.075);
            float ambience=0.05;
            float diff=max(dot(sn,ld),0.0);
            float diff2=max(dot(sn,ld2),0.0);
            float spec=sk_pow(max(dot(reflect(-ld,sn),-rd),0.0),8.0);
            float spec2=sk_pow(max(dot(reflect(-ld2,sn),-rd),0.0),8.0);
            float crv=clamp(curve(sp,0.125)*0.5+0.5,0.0,1.0);
            float shading=crv*0.75+0.25;
            float rnd=fract(sin(dot(sp,vec3(7,157,113)))*43758.4543);
            float tRange=0.25;
            float nDepth=0.03;
            vec3 hf=normalize(rd+ld);
            float ss=tRange*0.5-map(sp-sn*(nDepth+rnd*0.005)+hf*tRange*0.5)+(tRange-map(sp-sn*(nDepth*2.0+rnd*0.01)+hf*tRange))*0.5;
            hf=normalize(rd+ld2);
            float ss2=tRange*0.5-map(sp-sn*(nDepth+rnd*0.005)+hf*tRange*0.5)+(tRange-map(sp-sn*(nDepth*2.0+rnd*0.01)+hf*tRange))*0.5;
            ss=max(ss,0.0);
            ss2=max(ss2,0.0);
            vec3 rCol=getGrey(texCol)*0.5+texCol*0.5;
            vec3 sCol=texCol*0.5+0.5;
            sceneCol+=(rCol*(diff+ambience)+blackbodyPalette(ss*0.6)*sCol*12.0+spec*texCol*2.0)*atten;
            sceneCol+=(rCol*(diff2+ambience)+blackbodyPalette(ss2*0.6)*sCol*12.0+spec2*texCol*2.0)*atten2;
            sceneCol*=shading*ao;
        }
        fragColor=vec4(sqrt(clamp(sceneCol,0.0,1.0)),1.0);
        vec3 top=color1.rgb;
        vec3 bot = vec3(0);
        bot=fragColor.rgb*texColor.a;
        if((GGG_on>0.5)){
            bot=vec3(greyScale(fragColor.rgb))*texColor.a;
        }
        vec3 result=hsv2rgb(vec3(rgb2hsv(top).r,rgb2hsv(bot).gb));
        vec4 finalFrag=vec4(result,texColor.a);
        _ac_out=mix(texColor,finalFrag,alpha)*texColor.a;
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
    typeX = int(floor(p_typeX + 0.5));
    EVO = int(floor(p_EVO + 0.5));
    scale = p_scale;
    XXA = p_XXA;
    PROGRESS = p_PROGRESS;
    XXD = p_XXD;
    XXE = p_XXE;
    XXG = p_XXG;
    A1 = degrees(p_A1);
    angle = degrees(p_angle);
    ORIENT_x = p_ORIENT_x;
    ORIENT_y = p_ORIENT_y;
    ORIENT_z = p_ORIENT_z;
    color1 = p_color1;
    GGG_on = p_GGG_on;
    hardness = p_hardness;
    XXB = p_XXB;
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    alpha = p_alpha;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
