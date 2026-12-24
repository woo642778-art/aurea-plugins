// Electric Rough - ported to AUREA GLSL from SkSL.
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
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
vec2 position;
float progressa;
float progressb;
float progressd;
float progresse;
float scale;
float bright;
float alpha;
float angle;
vec4 color1;
vec4 color2;
vec4 color3;
vec4 color4;
int blendMode;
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
vec2 hash2(vec2 p){
    return _ac_img_i0((p+0.5)/256.0).xy;
}
vec4 voronoi(in vec2 x){
    vec2 n=floor(x);
    vec2 f=fract(x);
    vec2 o = vec2(0);
    vec2 mg = vec2(0),mr = vec2(0);
    float oldDist = 0.0;
    float md=8.0;
    for(int j=-1; j<=1; j++)for(int i=-1; i<=1; i++){
        vec2 g=vec2(float(i),float(j));
        o=hash2(n+g);
        vec2 r=g+o-f;
        float d=dot(r,r);
        if(d<md){
            md=d;
            mr=r;
            mg=g;
        }
    }
    oldDist=md;
    md=8.0;
    for(int j=-2; j<=2; j++)for(int i=-2; i<=2; i++){
        vec2 g=mg+vec2(float(i),float(j));
        o=hash2(n+g);
        vec2 r=g+o-f;
        if(dot(mr-r,mr-r)>0.00001)md=min(md,dot(0.5*(mr+r),normalize(r-mr)));
    }
    return vec4(md,mr,oldDist);
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec2 TanRyu = vec2(0);
    TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
    TanRyu.y*=acLayerSize.y/acLayerSize.x;
    TanRyu/=scale;
    TanRyu*=rot2m((0.0+angle)*0.0174533);
    TanRyu+=vec2((0.0+position.x),(250.0+position.y))*vec2(-1.0,1.0)/500.0;
    vec4 fragColor = vec4(0);
    vec2 uv=TanRyu;
    float pauseFreq=progressd;
    float pauseScale=1.0;
    float scaledTime=progressb*0.50;
    scaledTime+=0.05*uv.x;
    float sinTime=sin(pauseFreq*scaledTime);
    float sinTimeOffset=sin(pauseFreq*scaledTime-0.5*3.141);
    float timeStep=scaledTime+pauseScale*(sinTime/pauseFreq);
    vec2 p=uv;
    vec4 c = vec4(0);
    p*=4.0;
    p.x=0.5-timeStep*3.0;
    p.y=0.5-timeStep*3.0;
    c=voronoi(p);
    float cellPos=(p.y+c.z)+timeStep*3.0;
    uv.x+=1.5*(2.0*c.x-0.33)*(uv.y-0.5);
    uv.x*=0.25;
    p=uv;
    p.y=max(p.y,0.5);
    p*=12.0;
    p.x+=timeStep*16.0;
    p.y+=timeStep*32.0;
    c=voronoi(p);
    fragColor=0.5*vec4(c.x);
    float d=0.0;
    float edgeScale=1.0-2.0*abs(progressa-0.5);
    float scaleMulti=sk_pow(0.5*sinTime+0.5,2.0);
    float dScale=2.0*edgeScale*(0.25+0.75*sk_pow(0.5*sinTimeOffset+0.5,2.0));
    p.y=0.5*12.0+timeStep*3.0;
    c=dScale*voronoi(p);
    d=(uv.y+c.x-0.75);
    p.x=uv.x*12.0-timeStep*6.0;
    p.y=4.5*12.0-timeStep*3.0;
    c=dScale*voronoi(p);
    d=mix(d,(uv.y-c.x-0.25),0.5);
    d=1.0-abs(d);
    fragColor=vec4(d);
    float lineWidth=d+progresse*scaleMulti*edgeScale;
    fragColor=mix(vec4(color2),vec4(color3),scaleMulti)*sk_smoothstep(1.0,1.005,lineWidth);
    fragColor+=edgeScale*sk_pow(scaleMulti*sk_smoothstep(0.75,1.005,lineWidth),16.0)*0.5*vec4(color4);
    fragColor+=color1;
    vec4 factor=mix(texColorX,fragColor,1.0);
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
    vec4 gfinal=mix(texColor,resultfinal,alpha);
    _ac_out=newLayer(texColor,gfinal)*texColor.a;
}
vec4 sk_main(vec2 coord) {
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

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    position = p_position;
    progressa = p_progressa;
    progressb = p_progressb;
    progressd = p_progressd;
    progresse = p_progresse;
    scale = p_scale;
    bright = p_bright;
    alpha = p_alpha;
    angle = degrees(p_angle);
    color1 = p_color1;
    color2 = p_color2;
    color3 = p_color3;
    color4 = p_color4;
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
