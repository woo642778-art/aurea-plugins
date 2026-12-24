// Linescape - ported to AUREA GLSL from SkSL.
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
float AMOUNT;
float progressa;
float progressb;
float scale;
float bright;
float alpha;
float angle;
vec4 color1;
vec4 color2;
int blendMode;
int mkOver;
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
vec2 acLayerSize = vec2(0);
vec2 acLayerCenter = vec2(0);
vec2 acLayerCenterNorm = vec2(0);
vec2 acLayerPivot = vec2(0);
mat4 acLayerToScreen = mat4(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec2 _ac_layerToNorm(vec2 uv) { vec3 a = fromLayer * vec3(vec2(uv.x, 1.0 - uv.y) * layer, 1.0); return _ac_norm(a.xy / a.z - screen.xy); }
mat2 rot2m(float a){
    float s=sin(a);
    float c=cos(a);
    return mat2(c,-s,s,c);
}
vec2 l2s(vec2 v){
    return (vec4(v,0.0,1.0)*acLayerToScreen).xy;
}
const float PI=3.141592654;
vec2 hash(vec2 p){
    p=vec2(dot(p,vec2(127.1,311.7)),dot(p,vec2(269.5,183.3)));
    return -1.0+2.0*fract(sin(p)*43758.5453123);
}
float noise(in vec2 p){
    const float K1=0.366025404;
    const float K2=0.211324865;
    vec2 i=floor(p+(p.x+p.y)*K1);
    vec2 a=p-i+(i.x+i.y)*K2;
    vec2 o=(a.x>a.y)?vec2(1.0,0.0):vec2(0.0,1.0);
    vec2 b=a-o+K2;
    vec2 c=a-1.0+2.0*K2;
    vec3 h=max(0.5-vec3(dot(a,a),dot(b,b),dot(c,c)),0.0);
    vec3 n=h*h*h*h*vec3(dot(a,hash(i+0.0)),dot(b,hash(i+o)),dot(c,hash(i+1.0)));
    return dot(n,vec3(70.0));
}
const mat2 m=mat2(0.80,0.60,-0.60,0.80);
float fbm4(in vec2 p){
    float f=0.0;
    f+=0.5000*noise(p);
    p=m*p*2.02;
    f+=0.2500*noise(p);
    p=m*p*2.03;
    f+=0.1250*noise(p);
    p=m*p*2.01;
    f+=0.0625*noise(p);
    return f;
}
float fbm6(in vec2 p){
    float f=0.0;
    f+=0.5000*noise(p);
    p=m*p*2.02;
    f+=0.2500*noise(p);
    p=m*p*2.03;
    f+=0.1250*noise(p);
    p=m*p*2.01;
    f+=0.0625*noise(p);
    p=m*p*2.04;
    f+=0.031250*noise(p);
    p=m*p*2.01;
    f+=0.015625*noise(p);
    return f;
}
mat4 CreatePerspectiveMatrix(in float fov,in float aspect,in float near,in float far){
    mat4 m=mat4(0.0);
    float angle=(fov/180.0)*PI;
    float f=1.0/tan(angle*0.5);
    m[0][0]=f/aspect;
    m[1][1]=f;
    m[2][2]=(far+near)/(near-far);
    m[2][3]=-1.0;
    m[3][2]=(2.0*far*near)/(near-far);
    return m;
}
mat4 CamControl(vec3 eye,float pitch){
    float cosPitch=cos(pitch);
    float sinPitch=sin(pitch);
    vec3 xaxis=vec3(1,0,0.0);
    vec3 yaxis=vec3(0.0,cosPitch,sinPitch);
    vec3 zaxis=vec3(0.0,-sinPitch,cosPitch);
    mat4 viewMatrix=mat4(vec4(xaxis.x,yaxis.x,zaxis.x,0),vec4(xaxis.y,yaxis.y,zaxis.y,0),vec4(xaxis.z,yaxis.z,zaxis.z,0),vec4(-dot(xaxis,eye),-dot(yaxis,eye),-dot(zaxis,eye),1));
    return viewMatrix;
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec2 TanRyu = vec2(0);
    TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
    TanRyu.y*=acLayerSize.y/acLayerSize.x;
    TanRyu/=scale;
    TanRyu*=rot2m((-180.0+angle)*0.0174533);
    TanRyu+=vec2((-250.0),(200.0))*vec2(-1.0,1.0)/500.0;
    vec4 fragColor = vec4(0);
    vec2 uv=TanRyu;
    vec2 p=2.0*uv-1.0;
    p.x*=acScreenSize.x/acScreenSize.y;
    vec3 eye=vec3(0.0,0.25+0.25*cos(0.5*progressa),-1.0);
    mat4 projmat=CreatePerspectiveMatrix(50.0,acScreenSize.x/acScreenSize.y,0.1,10.0);
    mat4 viewmat=CamControl(eye,-5.0*PI/180.0);
    mat4 vpmat=viewmat*projmat;
    vec3 col=vec3(0.0);
    vec3 acc=vec3(0.0);
    float d = 0.0;
    vec4 pos=vec4(0.0);
    float lh=-acScreenSize.y;
    float off=0.1*progressb;
    float h=0.0;
    float z=0.1;
    float zi=0.05;
    {
        float i=0.0;
        for(int _ac_l1=0; _ac_l1<32; _ac_l1++){
            if(_ac_l1>0){
                ++i;
            }
            if(!(i<(AMOUNT)))break;
            {
                pos=vec4(p.x,0.5*fbm4(0.5*vec2(eye.x+p.x,z+off)),eye.z+z,1.0);
                h=(vpmat*pos).y-p.y;
                if(h>lh){
                    d=abs(h);
                    col=vec3(d<0.005?sk_smoothstep(1.0,0.0,d*192.0):0.0);
                    col*=exp(-0.1*float(i));
                    acc+=col;
                    lh=h;
                }
                z+=zi;
            }
        }
    }
    col=sqrt(clamp(acc,0.0,1.0));
    vec3 bkg=vec3(0.0,0.0,0.0);
    vec2 r=-1.0+2.0*(uv);
    float vb=max(abs(r.x),abs(r.y));
    col*=(0.15+0.85*(1.0-exp(-(1.0-vb)*30.0)));
    fragColor=vec4(col,1.0);
    const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
    vec4 gradmap = vec4(0);
    float luminance=dot(fragColor.rgb,luminanceWeighting);
    gradmap=mix(color1,color2,luminance)*fragColor.a;
    vec4 factor=mix(texColorX,gradmap,alpha);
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
    _ac_out=resultfinal;
}
vec4 mkOriginal(vec2 coord) {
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


vec4 sk_main(vec2 coord) {
    vec4 g = mkOriginal(coord);
    if (mkOver == 2) return g;
    vec4 s = sk_image(coord);
    vec3 light = g.rgb;
    vec3 rgb = mkOver == 1 ? s.rgb + light : s.rgb + light - s.rgb * light;
    float a = max(s.a, clamp(max(light.r, max(light.g, light.b)), 0.0, 1.0) * g.a);
    return vec4(clamp(rgb, vec3(0.0), vec3(a)), a);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    AMOUNT = p_AMOUNT;
    progressa = p_progressa;
    progressb = p_progressb;
    scale = p_scale;
    bright = p_bright;
    alpha = p_alpha;
    angle = degrees(p_angle);
    color1 = p_color1;
    color2 = p_color2;
    blendMode = int(floor(p_blendMode + 0.5));
    mkOver = int(floor(p_mkOver + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
