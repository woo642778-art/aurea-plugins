// Firework Particle - ported to AUREA GLSL from SkSL.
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
int blendMode;
vec2 position;
float progress;
float orientX;
float orientY;
float scale;
float bright;
float alpha;
float AMOUNT;
float SPARKS;
float onecolor_on;
vec4 color1;
vec4 color2;
int mkOver;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }


















vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 acLayerSize = vec2(0);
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
float n21(vec2 n){
    return fract(sin(dot(n,vec2(12.9898,4.1414)))*43758.5453);
}
vec2 randomSpark(float noise){
    vec2 v0=vec2((noise-0.5)*13.0,(fract(noise*123.0)-0.5)*15.0);
    return v0;
}
vec2 circularSpark(float i,float noiseId,float noiseSpark){
    noiseId=fract(noiseId*7897654.45);
    float a=(6.28/SPARKS)*i;
    float speed=10.0*clamp(noiseId,0.7,1.0);
    float x=sin(a+orientX*((noiseId-0.5)*3.0));
    float y=cos(a+orientY*(fract(noiseId*4567.332)-0.5)*2.0);
    vec2 v0=vec2(x,y)*speed;
    return v0;
}
vec2 rocket(vec2 start,float t){
    float y=t;
    float x=sin(y*10.0+cos(t*3.0))*0.1;
    vec2 p=start+vec2(x,y*8.0);
    return p;
}
vec3 firework(vec2 uv,float index,float pauseTime){
    vec3 col=vec3(0.0);
    float timeScale=1.0;
    vec2 gravity=vec2(0.0,-9.8);
    float explodeTime=0.9;
    float rocketTime=1.1;
    float episodeTime=rocketTime+explodeTime+pauseTime;
    float ratio=acScreenSize.x/acScreenSize.y;
    float timeScaled=(progress-pauseTime)/timeScale;
    float id=floor(timeScaled/episodeTime);
    float et=mod(timeScaled,episodeTime);
    float noiseId=n21(vec2(id+1.0,index+1.0));
    float scale=clamp(fract(noiseId*567.53)*30.0,10.0,30.0);
    uv*=scale;
    rocketTime-=(fract(noiseId*1234.543)*0.5);
    vec2 pRocket=rocket(vec2(0.0+((noiseId-0.5)*scale*ratio),0.0-scale/2.0),clamp(et,0.0,rocketTime));
    if(et<rocketTime){
        float rd=length(uv-pRocket);
        col+=sk_pow(0.05/rd,1.9)*vec3(0.9,0.3,0.0);
    }
    if(et>rocketTime&&et<(rocketTime+explodeTime)){
        float burst=sign(fract(noiseId*44432.22)-0.6);
        {
            int i=0;
            for(int _ac_l1=0; _ac_l1<22; _ac_l1++){
                if(_ac_l1>0){
                    i++;
                }
                if(!(i<int(SPARKS)))break;
                {
                    vec2 center=pRocket;
                    float fi=float(i);
                    float noiseSpark=fract(n21(vec2(id*10.0+index*20.0,float(i+1)))*332.44);
                    float t=et-rocketTime;
                    vec2 v0 = vec2(0);
                    if(fract(noiseId*3532.33)>0.5){
                        v0=randomSpark(noiseSpark);
                        t-=noiseSpark*(fract(noiseId*543.0)*0.2);
                    }
                    else {
                        v0=circularSpark(fi,noiseId,noiseSpark);
                        if((fract(noiseId*973.22)-0.5)>0.0){
                            float re=mod(fi,4.0+10.0*noiseId);
                            t-=floor(re/2.0)*burst*0.1;
                        }
                        else {
                            t-=mod(fi,2.0)==0.0?0.0:burst*0.5*clamp(noiseId,0.3,1.0);
                        }
                    }
                    vec2 s=v0*t+(gravity*t*t)/2.0;
                    vec2 p=center+s;
                    float d=length(uv-p);
                    if(t>0.0){
                        float fade=clamp((1.0-t/explodeTime),0.0,1.0);
                        vec3 sparkColor=vec3(noiseId*0.9,0.5*fract(noiseId*456.33),0.5*fract(noiseId*1456.33));
                        vec3 c=(0.05/d)*sparkColor;
                        col+=c*fade;
                    }
                }
            }
        }
    }
    return col;
}
void _ac_main(){
    vec4 texColorX=vec4(0.0,0.0,0.0,1.0);
    vec4 texColor=_ac_tex(acScreenNorm);
    vec4 result = vec4(0);
    vec2 uv=acScreenNorm;
    uv/=scale;
    uv+=position*vec2(-1.0,1.0)/500.0;
    uv-=0.5;
    uv.x*=acScreenSize.x/acScreenSize.y;
    vec3 col=vec3(0.0);
    {
        float i=0.0;
        for(int _ac_l2=0; _ac_l2<22; _ac_l2++){
            if(_ac_l2>0){
                i+=1.0;
            }
            if(!(i<AMOUNT))break;
            {
                col+=firework(uv,i+1.0,(i*(AMOUNT/60.0)));
            }
        }
    }
    result=vec4(col,1.0);
    const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
    vec4 gradmap = vec4(0);
    float luminance=dot(result.rgb,luminanceWeighting);
    gradmap=mix(color1,color2,luminance)*result.a;
    vec4 factor = vec4(0);
    if((onecolor_on>0.5)){
        factor=mix(texColorX,gradmap,alpha);
    }
    else {
        factor=mix(texColorX,result,alpha);
    }
    vec4 resultfinal = vec4(0);
    if(blendMode==0){
        resultfinal=(factor*bright)*texColor.a;
    }
    else if(blendMode==1){
        factor*=bright;
        resultfinal=vec4(1.0-((1.0-(texColor.rgb/texColor.a))*(1.0-factor.rgb)),1.0)*texColor.a;
    }
    _ac_out=mix(texColor,resultfinal,alpha)*texColor.a;
}
vec4 mkOriginal(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    vec3 _ac_c = fromLayer * vec3(layer * 0.5, 1.0);
    vec2 _ac_scale = vec2(length(fromLayer[0].xy), length(fromLayer[1].xy));
    acLayerSize = layer * _ac_scale;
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
    blendMode = int(floor(p_blendMode + 0.5));
    position = p_position;
    progress = p_progress;
    orientX = p_orientX;
    orientY = p_orientY;
    scale = p_scale;
    bright = p_bright;
    alpha = p_alpha;
    AMOUNT = p_AMOUNT;
    SPARKS = p_SPARKS;
    onecolor_on = p_onecolor_on;
    color1 = p_color1;
    color2 = p_color2;
    mkOver = int(floor(p_mkOver + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
