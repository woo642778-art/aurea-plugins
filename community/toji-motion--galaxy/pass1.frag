// Galaxy - ported to AUREA GLSL from SkSL.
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
vec4 sk_i0(vec2 p) { vec4 c = textureLod(getFile(tx_i0), p / vec2(500.0, 249.0), 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 sk_i1(vec2 p) { vec4 c = textureLod(getFile(tx_i1), p / vec2(420.0, 209.0), 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 sk_i2(vec2 p) { vec4 c = textureLod(getFile(tx_i2), p / vec2(1024.0, 576.0), 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 screen;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
vec4 color1;
vec4 color2;
vec4 color3;
vec2 position;
float progressa;
float scale;
float bright;
float alpha;
float angle;
int blendMode;
int mkOver;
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
vec4 _ac_img_i1(vec2 uv) { return vec4(sk_i1(uv)); }
vec4 _ac_img_i2(vec2 uv) { return vec4(sk_i2(uv)); }
vec2 _ac_layerToNorm(vec2 uv) { vec3 a = fromLayer * vec3(vec2(uv.x, 1.0 - uv.y) * layer, 1.0); return _ac_norm(a.xy / a.z - screen.xy); }
mat2 rot2m(float a){
    float s=sin(a);
    float c=cos(a);
    return mat2(c,-s,s,c);
}
vec2 l2s(vec2 v){
    return (vec4(v,0.0,1.0)*acLayerToScreen).xy;
}
const float RETICULATION=3.0;
const float NB_ARMS=5.0;
const float COMPR=0.1;
const float SPEED=0.1;
const float GALAXY_R=1.0/2.0;
const float BULB_R=1.0/4.0;
float tex(vec2 uv){
    float n=_ac_img_i0(uv).r;
    return 1.0-abs(2.0*n-1.0);
}
float noise(vec2 uv){
    float v=0.0;
    float a=-SPEED*progressa,co=cos(a),si=sin(a);
    mat2 M=mat2(co,-si,si,co);
    const int L=7;
    float s=1.0;
    for(int i=0; i<L; i++){
        uv=M*uv;
        float b=tex(uv*s);
        v+=1.0/s*sk_pow(b,RETICULATION);
        s*=2.0;
    }
    return v/2.0;
}
bool keyToggle(int ascii){
    return (_ac_img_i2(vec2((0.5+float(ascii))/256.0,0.75)).x>0.0);
}
void _ac_main(){
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
    vec4 zeroo=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-texColorX.rgb)),1.0)*texColor.a;
    vec2 TanRyu = vec2(0);
    TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
    TanRyu.y*=acLayerSize.y/acLayerSize.x;
    TanRyu/=scale;
    TanRyu*=rot2m(angle*0.0174533);
    TanRyu+=position*vec2(-1.0,1.0)/500.0;
    vec4 result = vec4(0);
    vec2 uv=TanRyu;
    vec3 col = vec3(0);
    float rho=length(uv);
    float ang=atan(uv.y,uv.x);
    float shear=2.0*log(rho);
    float c=cos(shear),s=sin(shear);
    mat2 R=mat2(c,-s,s,c);
    float r = 0.0;
    r=rho/GALAXY_R;
    float dens=exp(-r*r);
    r=rho/BULB_R;
    float bulb=exp(-r*r);
    float phase=NB_ARMS*(ang-shear);
    ang=ang-COMPR*cos(phase)+SPEED*progressa;
    uv=rho*vec2(cos(ang),sin(ang));
    float spires=1.0+NB_ARMS*COMPR*sin(phase);
    dens*=0.7*spires;
    float gaz=noise(0.09*1.2*R*uv);
    float gaz_trsp=sk_pow((1.0-gaz*dens),2.0);
    float ratio=0.8*TanRyu.y;
    float stars1=_ac_img_i1(ratio*uv+0.5).r,stars2=_ac_img_i0(ratio*uv+0.5).r,stars=sk_pow(1.0-(1.0-stars1)*(1.0-stars2),5.0);
    if(keyToggle(49))gaz_trsp=1.0/1.7;
    if(keyToggle(50))stars=0.0;
    if(keyToggle(51))bulb=0.0;
    if(keyToggle(52))dens=0.3*spires;
    col=mix(vec3(color3.rgb),gaz_trsp*(1.7*vec3(color1.rgb))+1.2*stars,dens);
    col=mix(col,1.2*vec3(color2.rgb),bulb);
    result=vec4(col,1.0);
    vec4 factor=mix(texColorX,result,alpha);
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
    color1 = p_color1;
    color2 = p_color2;
    color3 = p_color3;
    position = p_position;
    progressa = p_progressa;
    scale = p_scale;
    bright = p_bright;
    alpha = p_alpha;
    angle = degrees(p_angle);
    blendMode = int(floor(p_blendMode + 0.5));
    mkOver = int(floor(p_mkOver + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
