// Lightning Flash - ported to AUREA GLSL from SkSL.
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
float autop_on;
float freq;
float SPEED;
float LGT;
float scale;
float angle;
vec2 position;
vec2 stretch;
float alpha;
float hardness;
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
float rand(vec2 co){
    return fract(sin(dot(co.xy,vec2(12.9898,78.233)))*43758.5453);
}
float sdUnevenCapsule(in vec2 p,in vec2 a,in vec2 b,in float r1,in float r2){
    vec2 pa=p-a,ba=b-a;
    float h=clamp(dot(pa,ba)/dot(ba,ba),0.0,1.0);
    return length(pa-ba*h)-mix(r1,r2,h);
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
        float iTime=acTime;
        vec2 TanRyu = vec2(0);
        TanRyu=((vec2(acScreenNorm.x,1.0-acScreenNorm.y)*acScreenSize)-acLayerCenter)/acLayerSize;
        TanRyu.y*=acLayerSize.y/acLayerSize.x;
        TanRyu/=scale;
        TanRyu*=rot2m((-180.0+angle)*0.0174533);
        TanRyu+=vec2((0.0-position.x),(-100.0+position.y))*vec2(-1.0,1.0)/500.0;
        vec2 scaleVec = vec2(0);
        scaleVec=vec2(scale*stretch.x,scale*stretch.y);
        TanRyu/=scaleVec;
        vec4 fragColor = vec4(0);
        vec2 uv=TanRyu;
        float my_iTime=SPEED;
        float NEWFREQ=(autop_on>0.5)?freq+(acTime*1.5):freq;
        float t_base=floor(NEWFREQ*my_iTime);
        float t_off=1.0*rand(vec2(t_base,134.0))/freq;
        my_iTime+=t_off;
        t_base+=t_off;
        vec2 pos=vec2(1.0*(2.0*rand(vec2(t_base,995.0))-1.0),1.0+0.2*(2.0*rand(vec2(t_base,46.0))-1.0));
        float r=0.03;
        float a=radians(270.0)+radians(45.0)*(2.0*rand(vec2(t_base,13.0))-1.0);
        float d=1e10;
        float sum_len=0.0;
        float t=1.0;
        float len_max=8.0*t;
        vec2 branch_1_pos = vec2(0);
        float branch_1_len=0.0;
        float branch_1_r=0.0;
        float branch_1_a = 0.0;
        vec2 branch_2_pos = vec2(0);
        float branch_2_len=0.0;
        float branch_2_r=0.0;
        float branch_2_a = 0.0;
        {
            int i=0;
            for(int _ac_l1=0; _ac_l1<22; _ac_l1++){
                if(_ac_l1>0){
                    ++i;
                }
                if(!(i<int(LGT)))break;
                {
                    if(sum_len>=len_max)break;
                    if(i==3){
                        branch_1_pos=pos;
                        branch_1_len=sum_len;
                        branch_1_r=0.5*r;
                        branch_1_a=radians(270.0)+radians(90.0)*(2.0*rand(vec2(t_base,13.0))-1.0);
                    }
                    if(i==6){
                        branch_2_pos=pos;
                        branch_2_len=sum_len;
                        branch_2_r=0.5*r;
                        branch_2_a=radians(270.0)-radians(90.0)*(2.0*rand(vec2(t_base,17.0))-1.0);
                    }
                    float len=(LGT*0.01)+0.18*rand(vec2(300.0+float(i)+t_base,1337.0));
                    float a_next=mix(a,radians(270.0)+radians(40.0)*(2.0*rand(vec2(float(300*i)+t_base,1337.0))-1.0),0.9);
                    vec2 next=pos+len*vec2(cos(a),sin(a));
                    float r_next=0.9*r;
                    d=min(d,sdUnevenCapsule(uv,pos,next,r,r_next));
                    pos=next;
                    r=r_next;
                    a=a_next;
                    sum_len=sum_len+len;
                }
            }
        }
        for(int i=0; i<10; ++i){
            if(branch_1_len>=len_max)break;
            float len=0.07+0.07*rand(vec2(300.0+float(i)+t_base,1337.0));
            float a_next=mix(radians(270.0),branch_1_a+radians(40.0)*(2.0*rand(vec2(float(300*i)+t_base,1337.0))-1.0),0.5);
            vec2 next=branch_1_pos+len*vec2(cos(branch_1_a),sin(branch_1_a));
            float r_next=0.9*branch_1_r;
            d=min(d,sdUnevenCapsule(uv,branch_1_pos,next,branch_1_r,r_next));
            branch_1_pos=next;
            branch_1_r=r_next;
            branch_1_a=a_next;
            branch_1_len+=len;
        }
        for(int i=0; i<10; ++i){
            if(branch_2_len>=len_max)break;
            float len=0.07+0.07*rand(vec2(300.0+float(i)+t_base,1337.0));
            float a_next=mix(radians(270.0),branch_2_a+radians(40.0)*(2.0*rand(vec2(float(300*i)+t_base,1337.0))-1.0),0.5);
            vec2 next=branch_2_pos+len*vec2(cos(branch_2_a),sin(branch_2_a));
            float r_next=0.9*branch_2_r;
            d=min(d,sdUnevenCapsule(uv,branch_2_pos,next,branch_2_r,r_next));
            branch_2_pos=next;
            branch_2_r=r_next;
            branch_2_a=a_next;
            branch_2_len+=len;
        }
        vec3 sky=0.2*vec3(0,0,1)*clamp(sum_len,0.0,1.0)+0.1*vec3(1,1,1)*clamp(sum_len-0.8,0.0,1.0);
        fragColor=vec4(sky+clamp(0.9-sqrt(d+0.01),0.0,1.0)*sky*max(0.9*uv.y+2.0,0.0)+vec3(sk_smoothstep(0.0,-0.01,d)),1.0);
        const vec3 luminanceWeighting=vec3(0.2126,0.7152,0.0722);
        vec4 gradmap = vec4(0);
        float luminance=dot(fragColor.rgb,luminanceWeighting);
        gradmap=mix(color1,color2,luminance)*fragColor.a;
        vec4 factor=mix(texColorX,gradmap,1.0);
        vec4 resultfinal = vec4(0);
        if(blendMode==0){
            resultfinal=(factor*hardness)*texColor.a;
        }
        else if(blendMode==1){
            factor*=hardness;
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
    autop_on = p_autop_on;
    freq = p_freq;
    SPEED = p_SPEED;
    LGT = p_LGT;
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
