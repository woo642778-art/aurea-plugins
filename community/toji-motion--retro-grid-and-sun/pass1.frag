// Retro Grid and Sun - ported to AUREA GLSL from SkSL.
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
float scalex_on;
vec2 positionn;
float progressa;
float scalen;
float anglen;
float alphan;
vec2 position;
vec2 sstretch;
vec2 stretch;
float progressb;
float scale;
float angle;
float visible_on;
vec4 color1;
vec4 color3;
vec4 color4;
vec4 color2;
float alpha;
float bright;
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
float sun(vec2 uv,float battery){
    float val=sk_smoothstep(0.3,0.29,length(uv));
    float bloom=sk_smoothstep(0.7,0.0,length(uv));
    float cut=3.0*sin((uv.y+progressa*0.2*(battery+0.02))*100.0)+clamp(uv.y*14.0+1.0,-6.0,6.0);
    cut=clamp(cut,0.0,1.0);
    return clamp(val*cut,0.0,1.0)+bloom*0.6;
}
float grid(vec2 uv,float battery){
    vec2 size=vec2(uv.y,uv.y*uv.y*0.2)*0.01;
    uv+=vec2(0.0,progressb*4.0*(battery+0.05));
    uv=abs(fract(uv)-0.5);
    vec2 lines=sk_smoothstep(size,vec2(0.0),uv);
    lines+=sk_smoothstep(size*5.0,vec2(0.0),uv)*0.4*battery;
    return clamp(lines.x+lines.y,0.0,3.0);
}
void _ac_main(){
    if(1==0){
        _ac_out=_ac_tex(acScreenNorm.st);
    }
    else if(1==1){
        vec2 sscaleVec = vec2(0);
        sscaleVec=vec2(1.0*sstretch.x,1.0*sstretch.y);
        vec4 texColor=_ac_tex((acScreenNorm/sscaleVec));
        vec4 texColorX=vec4(0.0,0.0,0.0,1.0)*texColor.a;
        vec2 TanRyu = vec2(0);
        TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
        TanRyu.y*=acLayerSize.y/acLayerSize.x;
        if((visible_on>0.5)){
            TanRyu/=100.0;
        }
        else {
            TanRyu/=(scalex_on>0.5)?(scale+3.5):scale;
        }
        TanRyu*=rot2m((180.0+angle)*0.0174533);
        TanRyu+=vec2((0.0+position.x),(0.0+position.y))*vec2(-1.0,1.0)/500.0;
        vec2 sunst = vec2(0);
        sunst=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
        sunst.y*=acLayerSize.y/acLayerSize.x;
        sunst/=(scalex_on>0.5)?(scalen+3.5):scalen;
        sunst*=rot2m((180.0+anglen)*0.0174533);
        sunst+=vec2((375.0+positionn.x),(-180.0+positionn.y))*vec2(-1.0,1.0)/500.0;
        vec4 fragColor = vec4(0);
        vec2 scaleVec = vec2(0);
        scaleVec=vec2(1.0*stretch.x,1.0*stretch.y);
        vec2 uv=TanRyu/scaleVec;
        float battery=1.0;
        {
            float fog=sk_smoothstep(0.1,-0.02,abs(uv.y+0.2));
            vec3 col=vec3(0.0,0.1,0.2);
            if(uv.y<-0.2){
                uv.y=3.0/(abs(uv.y+0.2)+0.05);
                uv.x*=uv.y*1.0;
                float gridVal=grid(uv,battery);
                col=mix(col,vec3(color4.rgb),gridVal);
            }
            else {
                vec2 sunUV=sunst;
                sunUV+=vec2(0.75,0.2);
                col=vec3(color1.rgb);
                float sunVal=sun(sunUV,battery);
                col=mix(col,vec3(vec3(color3.rgb)),sunUV.y*2.0+0.2);
                col=mix(vec3(0.0,0.0,0.0),col,(sunVal*alphan));
                col+=mix(col,mix(vec3(color4.rgb),vec3(0.0,0.0,0.2),clamp(uv.y*3.5+3.0,0.0,1.0)),vec3(1.0,1.0,1.0));
                col=mix(col,vec3(0.0,0.0,0.2),1.0-sk_smoothstep(0.075-0.0001,0.075,vec3(1.0,1.0,1.0)));
            }
            col+=fog*fog*fog;
            col=mix(vec3(color2.rgb),col,battery*0.7);
            fragColor=vec4(col,1.0);
        }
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
        _ac_out=mix(texColor,resultfinal,alpha);
    }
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
    scalex_on = p_scalex_on;
    positionn = p_positionn;
    progressa = p_progressa;
    scalen = p_scalen;
    anglen = degrees(p_anglen);
    alphan = p_alphan;
    position = p_position;
    sstretch = vec2(p_sstretchX, p_sstretchY);
    stretch = vec2(p_stretchX, p_stretchY);
    progressb = p_progressb;
    scale = p_scale;
    angle = degrees(p_angle);
    visible_on = p_visible_on;
    color1 = p_color1;
    color3 = p_color3;
    color4 = p_color4;
    color2 = p_color2;
    alpha = p_alpha;
    bright = p_bright;
    blendMode = int(floor(p_blendMode + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
