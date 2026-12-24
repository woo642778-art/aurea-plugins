// Plexus Triangle - ported to AUREA GLSL from SkSL.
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
float autoe_on;
float autob_on;
float autor_on;
float XXA;
float XXB;
float scale;
float angle;
vec2 position;
vec2 stretch;
float alpha;
float hardness;
int blendMode;
float invert_on;
float autos_on;
float autop_on;
float XXC;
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
float distLine(vec2 p,vec2 a,vec2 b){
    vec2 pa=p-a;
    vec2 ba=b-a;
    float t=clamp(dot(pa,ba)/dot(ba,ba),0.0,1.0);
    return length(pa-ba*t);
}
float line(vec2 p,vec2 a,vec2 b){
    float d=distLine(p,a,b);
    float m=sk_smoothstep((0.03),(0.01),(d));
    float d2=length(a-b);
    m*=sk_smoothstep((1.2),(0.8),(d2))*0.5+sk_smoothstep((0.05),(0.03),(abs(d2-0.75)));
    return m;
}
float distTriangle(in vec2 p,in vec2 p0,in vec2 p1,in vec2 p2){
    vec2 e0=p1-p0;
    vec2 e1=p2-p1;
    vec2 e2=p0-p2;
    vec2 v0=p-p0;
    vec2 v1=p-p1;
    vec2 v2=p-p2;
    vec2 pq0=v0-e0*clamp(dot(v0,e0)/dot(e0,e0),0.0,1.0);
    vec2 pq1=v1-e1*clamp(dot(v1,e1)/dot(e1,e1),0.0,1.0);
    vec2 pq2=v2-e2*clamp(dot(v2,e2)/dot(e2,e2),0.0,1.0);
    float s=sign(e0.x*e2.y-e0.y*e2.x);
    vec2 d=min(min(vec2(dot(pq0,pq0),s*(v0.x*e0.y-v0.y*e0.x)),vec2(dot(pq1,pq1),s*(v1.x*e1.y-v1.y*e1.x))),vec2(dot(pq2,pq2),s*(v2.x*e2.y-v2.y*e2.x)));
    return -sqrt(d.x)*sign(d.y);
}
float triangle(vec2 p,vec2 a,vec2 b,vec2 c){
    float d=distTriangle(p,a,b,c);
    float m=sk_smoothstep((0.03),(0.01),(d));
    float d2=length(a-b);
    m*=sk_smoothstep((1.2),(0.8),(d2))*0.5+sk_smoothstep((0.05),(0.03),(abs(d2-0.75)));
    return m;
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
vec2 getPos(vec2 id,vec2 offset){
    float FEVO=(autoe_on>0.5)?XXA+(acTime*0.5):XXA;
    vec2 n=N22(id+offset)*FEVO;
    return offset+sin(n)*0.4;
}
float layer_(vec2 uv){
    vec2 gv=fract(uv)-0.5;
    vec2 id=floor(uv);
    vec2 p[9];
    int i=0;
    for(int yk=0; yk<3; yk++){
        float y=float(yk)-1.0;
        for(int xk=0; xk<3; xk++){
            float x=float(xk)-1.0;
            p[yk*3+xk]=getPos(id,vec2(x,y));
        }
    }
    float t=(autob_on>0.5)?(XXB+acTime*0.5)*10.0:XXB*10.0;
    float m=0.0;
    for(int i=0; i<9; i++){
        m+=line(gv,p[4],p[i]);
        vec2 j=(p[i]-gv)*20.0;
        float sparkle=1.0/dot(j,j);
        m+=sparkle*(sin(t+fract(p[i].x)*10.0)*0.5+0.5);
        for(int yi=0; yi<9; yi++){
            if(yi<=i)continue;
            for(int zi=0; zi<9; zi++){
                if(zi<=yi)continue;
                float len1=abs(length(p[i]-p[yi]));
                float len2=abs(length(p[yi]-p[zi]));
                float len3=abs(length(p[i]-p[zi]));
                if((len1+len2+len3)<2.8){
                    m+=triangle(gv,p[i],p[yi],p[zi])*0.8;
                }
            }
        }
    }
    m+=line(gv,p[1],p[3]);
    m+=line(gv,p[1],p[5]);
    m+=line(gv,p[7],p[3]);
    m+=line(gv,p[7],p[5]);
    return m;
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
        float ROTATE=(autor_on>0.5)?angle+(acTime*2.5):angle;
        TanRyu*=rot2m((0.0+ROTATE)*0.0174533);
        TanRyu+=vec2((0.0+position.x),(0.0+position.y))*vec2(-1.0,1.0)/500.0;
        vec2 scaleVec = vec2(0);
        scaleVec=vec2(scale*stretch.x,scale*stretch.y);
        TanRyu/=scaleVec;
        vec4 fragColor = vec4(0);
        vec2 uv=TanRyu;
        float m=0.0;
        float mm=0.0;
        float t=(autop_on>0.5)?(XXC+acTime*0.5)*0.1:XXC*0.1;
        float s=sin(t);
        float c=cos(t);
        mat2 rot=mat2(c,-s,s,c);
        for(float i=0.0; i<1.0; i+=16.0){
            float z=fract(i+t);
            float size=mix(10.0,0.5,z);
            float fade=sk_smoothstep((0.0),(0.5),(z))*sk_smoothstep((1.0),(0.8),(z));
            m+=layer_(uv*size+i*20.0)*fade;
            mm+=layer_(uv*size+i*20.0);
        }
        vec3 base=sin(t*5.0*vec3(0.345,0.456,0.567))*0.4+0.6;
        vec3 col=(autos_on>0.5)?m*base:mm*color2.rgb;
        fragColor=vec4(col,0.0);
        if((invert_on>0.5)){
            fragColor=1.0-fragColor;
        }
        vec4 factor=newLayer(color1,fragColor);
        vec4 resultfinal = vec4(0);
        if(blendMode==0){
            resultfinal=(factor*hardness)*texColor.a;
        }
        else if(blendMode==1){
            factor*=1.0;
            vec4 c=factor+vec4(1.0)*(1.0-factor.a);
            resultfinal=vec4((texColor.rgb/texColor.a)*c.rgb,1.0)*texColor.a;
        }
        else if(blendMode==2){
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
    color1 = p_color1;
    color2 = p_color2;
    autoe_on = p_autoe_on;
    autob_on = p_autob_on;
    autor_on = p_autor_on;
    XXA = p_XXA;
    XXB = p_XXB;
    scale = p_scale;
    angle = degrees(p_angle);
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    alpha = p_alpha;
    hardness = p_hardness;
    blendMode = int(floor(p_blendMode + 0.5));
    invert_on = p_invert_on;
    autos_on = p_autos_on;
    autop_on = p_autop_on;
    XXC = p_XXC;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
