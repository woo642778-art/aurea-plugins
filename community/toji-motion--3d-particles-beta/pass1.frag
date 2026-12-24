// 3D Particles (Beta) - ported to AUREA GLSL from SkSL.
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
float AMOUNT;
float ROT_x;
float ROT_y;
float ROT_z;
float scale;
float PROGRESS;
float SPEED;
float angle;
float alpha;
vec4 color1;
vec4 color2;
float SPLITXYZ_on;
float ROT2;
float ROT3;
float ROT4;
float fParticleSize;
float fLength;
float FSEED;
float fMinDist;
float fMaxDist;
float fRepeatMin;
float fRepeatMax;
float fDepthFade;
float fBrightness;
vec2 position;
vec2 stretch;
float hardness;
int blendMode_ix;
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
float Random(float x){
    return fract(sin(x*123.456)*23.4567+sin(x*345.678)*45.6789+sin(x*456.789)*56.789);
}
vec3 GetParticleColour(vec3 vParticlePos,float fParticleSize,vec3 vRayDir){
    vec2 vNormDir=normalize(vRayDir.xy);
    float d1=dot(vParticlePos.xy,vNormDir.xy)/length(vRayDir.xy);
    vec3 vClosest2d=vRayDir*d1;
    vec3 vClampedPos=vParticlePos;
    vClampedPos.z=clamp(vClosest2d.z,vParticlePos.z-(fLength/60.0),vParticlePos.z+(fLength/60.0));
    float d=dot(vClampedPos,vRayDir);
    vec3 vClosestPos=vRayDir*d;
    vec3 vDeltaPos=vClampedPos-vClosestPos;
    float fClosestDist=length(vDeltaPos)/fParticleSize;
    float fShade=clamp(1.0-fClosestDist,0.0,1.0);
    fShade=fShade*exp2(-d*fDepthFade)*fBrightness;
    return vec3(fShade);
}
vec3 GetParticlePos(vec3 vRayDir,float fZPos,float fSeed){
    float fAngle=atan(vRayDir.x,vRayDir.y);
    float fAngleFraction=fract(fAngle/(3.14*2.0));
    float fSegment=floor(fAngleFraction*121.0+fSeed)+0.5-fSeed;
    float fParticleAngle=fSegment/121.0*(3.14*2.0);
    float fSegmentPos=fSegment/121.0;
    float fRadius=fMinDist+Random(fSegmentPos+fSeed)*(fMaxDist-fMinDist);
    float tunnelZ=vRayDir.z/length(vRayDir.xy/fRadius);
    tunnelZ+=fZPos;
    float fRepeat=fRepeatMin+Random(fSegmentPos+0.1+fSeed)*(fRepeatMax-fRepeatMin);
    float fParticleZ=(ceil(tunnelZ/fRepeat)-0.5)*fRepeat-fZPos;
    return vec3(sin(fParticleAngle)*fRadius,cos(fParticleAngle)*fRadius,fParticleZ);
}
vec3 Starfield(vec3 vRayDir,float fZPos,float fSeed){
    vec3 vParticlePos=GetParticlePos(vRayDir,fZPos,fSeed);
    return GetParticleColour(vParticlePos,fParticleSize,vRayDir);
}
vec3 RotateX(vec3 vPos,float fAngle){
    float s=sin(fAngle);
    float c=cos(fAngle);
    vec3 vResult=vec3(vPos.x,c*vPos.y+s*vPos.z,-s*vPos.y+c*vPos.z);
    return vResult;
}
vec3 RotateY(vec3 vPos,float fAngle){
    float s=sin(fAngle);
    float c=cos(fAngle);
    vec3 vResult=vec3(c*vPos.x+s*vPos.z,vPos.y,-s*vPos.x+c*vPos.z);
    return vResult;
}
vec3 RotateZ(vec3 vPos,float fAngle){
    float s=sin(fAngle);
    float c=cos(fAngle);
    vec3 vResult=vec3(c*vPos.x+s*vPos.y,-s*vPos.x+c*vPos.y,vPos.z);
    return vResult;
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
        float iTime=(autop_on>0.5)?PROGRESS+(acTime*SPEED):PROGRESS;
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
        vec2 vScreenPos=TanRyu;
        vec3 vRayDir=normalize(vec3(vScreenPos,1.0));
        vec3 vEuler=vec3(ROT_x,ROT_y,ROT_z)*0.01;
        if((SPLITXYZ_on>0.5)){
            vEuler=vec3(ROT2,ROT3,ROT4);
        }
        vRayDir=RotateX(vRayDir,vEuler.y);
        vRayDir=RotateY(vRayDir,vEuler.x);
        vRayDir=RotateZ(vRayDir,vEuler.z);
        float fShade=0.0;
        float a=0.2;
        float b=10.0;
        float c=1.0;
        float fZPos=5.0+iTime*c+sin(iTime*a)*b;
        float fSeed=FSEED;
        vec3 vResult=mix(vec3(0.0,0.0,0.0),vec3(0.0,0.0,0.0),vRayDir.y*0.5+0.5);
        {
            int i=0;
            for(int _ac_l1=0; _ac_l1<7; _ac_l1++){
                if(_ac_l1>0){
                    i++;
                }
                if(!(i<int(AMOUNT)))break;
                {
                    vResult+=Starfield(vRayDir,fZPos,fSeed);
                    fSeed+=1.234;
                }
            }
        }
        fragColor=vec4(sqrt(vResult),1.0);
        vec4 factor = vec4(0);
        const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
        float luminance=dot(fragColor.rgb,luminanceWeighting);
        vec4 gradmap=mix(color1,color2,luminance)*fragColor.a;
        factor=mix(texColorX,gradmap,1.0);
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
            resultfinal=(newLayer(texColor,factor)*hardness)*texColor.a;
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
    autop_on = p_autop_on;
    AMOUNT = p_AMOUNT;
    ROT_x = p_ROT_x;
    ROT_y = p_ROT_y;
    ROT_z = p_ROT_z;
    scale = p_scale;
    PROGRESS = p_PROGRESS;
    SPEED = p_SPEED;
    angle = degrees(p_angle);
    alpha = p_alpha;
    color1 = p_color1;
    color2 = p_color2;
    SPLITXYZ_on = p_SPLITXYZ_on;
    ROT2 = p_ROT2;
    ROT3 = p_ROT3;
    ROT4 = p_ROT4;
    fParticleSize = p_fParticleSize;
    fLength = p_fLength;
    FSEED = p_FSEED;
    fMinDist = p_fMinDist;
    fMaxDist = p_fMaxDist;
    fRepeatMin = p_fRepeatMin;
    fRepeatMax = p_fRepeatMax;
    fDepthFade = p_fDepthFade;
    fBrightness = p_fBrightness;
    position = p_position;
    stretch = vec2(p_stretchX, p_stretchY);
    hardness = p_hardness;
    blendMode_ix = int(floor(p_blendMode_ix + 0.5));
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
