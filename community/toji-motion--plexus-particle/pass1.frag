// Plexus Particle+ - ported to AUREA GLSL from SkSL.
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
float ITER;
float autop_on;
float autob_on;
float progressb;
float progressc;
float autor_on;
float autos_on;
float progressa;
float scale;
float angle;
vec2 position;
vec2 stretch;
float bright;
float alpha;
vec4 color1;
vec4 color2;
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
mat2 rot2m(float a){
    float s=sin(a);
    float c=cos(a);
    return mat2(c,-s,s,c);
}
vec2 l2s(vec2 v){
    return (vec4(v,0.0,1.0)*acLayerToScreen).xy;
}
float DistLine(vec2 p,vec2 a,vec2 b){
    vec2 pa=p-a;
    vec2 ba=b-a;
    float t=clamp(dot(pa,ba)/dot(ba,ba),0.0,1.0);
    return length(pa-ba*t);
}
float N21(vec2 p){
    p=fract(p*vec2(233.34,851.73));
    p+=dot(p,p+23.45);
    return fract(p.x*p.y);
}
vec2 N22(vec2 p){
    float n=N21(p);
    return vec2(n,N21(p+n));
}
vec2 GetPos(vec2 id,vec2 offs){
    float xnxx=(autop_on>0.5)?progressb+(acTime*2.0):progressb;
    vec2 n=N22(id+offs)*xnxx;
    return offs+sin(n)*0.4;
}
float Line(vec2 p,vec2 a,vec2 b){
    float d=DistLine(p,a,b);
    float m=sk_smoothstep((0.03),(0.01),(d));
    float d2=length(a-b);
    m*=sk_smoothstep((1.2),(0.8),(d2))*0.5+sk_smoothstep((0.05),(0.03),(abs(d2-0.75)));
    return m;
}
float Layer(vec2 uv){
    float m=0.0;
    vec2 gv=fract(uv)-0.5;
    vec2 id=floor(uv);
    vec2 p[9];
    int i=0;
    for(int yi=0; yi<3; yi++){
        float y=float(yi)-1.0;
        for(int xi=0; xi<3; xi++){
            float x=float(xi)-1.0;
            p[yi*3+xi]=GetPos(id,vec2(x,y));
        }
    }
    float t=(autob_on>0.5)?(progressc+(acTime*0.5))*10.0:progressc*10.0;
    for(int i=0; i<9; i++){
        m+=Line(gv,p[4],p[i]);
        vec2 j=(p[i]-gv)*15.0;
        float sparkle=1.0/dot(j,j);
        m+=sparkle*(sin(t+fract(p[i].x)*10.0)*0.5+0.5);
    }
    m+=Line(gv,p[1],p[3]);
    m+=Line(gv,p[1],p[5]);
    m+=Line(gv,p[5],p[7]);
    m+=Line(gv,p[7],p[3]);
    return m;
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
        TanRyu/=(2.0*scale);
        TanRyu*=rot2m(((autor_on>0.5)?angle+(acTime*1.25):angle)*0.0174533);
        TanRyu+=position*vec2(-1.0,1.0)/500.0;
        vec2 scaleVec = vec2(0);
        scaleVec=vec2(scale*stretch.x,scale*stretch.y);
        TanRyu/=scaleVec;
        vec4 result = vec4(0);
        vec2 uv=TanRyu;
        vec2 mouse=(vec2(0,0)/uv)-0.5;
        float m=0.0;
        float t=(autos_on>0.5)?(progressa+(acTime*0.5))*0.1:progressa*0.1;
        float s=sin(t);
        float c=cos(t);
        mat2 rot=mat2(c,-s,s,c);
        if((autor_on>0.5)){
            uv*=rot;
        }
        {
            float i=0.0;
            for(int _ac_l1=0; _ac_l1<3; _ac_l1++){
                if(_ac_l1>0){
                    i+=(21.0-ITER);
                }
                if(!(i<1.0))break;
                {
                    float z=fract(i+t);
                    float size=mix(10.0,0.5,z);
                    float fade=sk_smoothstep((0.0),(0.5),(z))*sk_smoothstep((1.0),(0.8),(z));
                    m+=Layer(uv*size+i*20.0-mouse)*fade;
                }
            }
        }
        vec3 col=vec3(m);
        result=vec4(col,1.0);
        const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
        vec4 gradmap = vec4(0);
        float luminance=dot(result.rgb,luminanceWeighting);
        gradmap=mix(color1,color2,luminance)*result.a;
        vec4 factor=mix(texColorX,gradmap,1.0);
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
    ITER = p_ITER;
    autop_on = p_autop_on;
    autob_on = p_autob_on;
    progressb = p_progressb;
    progressc = p_progressc;
    autor_on = p_autor_on;
    autos_on = p_autos_on;
    progressa = p_progressa;
    scale = p_scale;
    angle = degrees(p_angle);
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    bright = p_bright;
    alpha = p_alpha;
    color1 = p_color1;
    color2 = p_color2;
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
