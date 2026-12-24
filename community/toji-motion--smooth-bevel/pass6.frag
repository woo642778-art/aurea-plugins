// [X] Smooth Bevel+ - ported to AUREA GLSL from SkSL.
// Source: Toji Motion and Tanryu, collected by anxyis. Licence: GPL-3.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return textureLod(fb1, p / aurea.region.zw, 0.0); }
vec4 sk_b0(vec2 p) { return textureLod(t2_b0, p / aurea.region.zw, 0.0); }
vec4 screen;
float radius;
float angle_d;
float angle_s;
vec2 intensity;
vec2 elevation;
float spec;
vec4 color_d;
vec4 color_s;
float iter;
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
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec4 _ac_tex_b0(vec2 uv) { return vec4(sk_b0(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec2 encodeFloat(float v){
    vec2 enc=fract(vec2(1.0,255.0)*v);
    enc.x-=enc.y/255.0;
    return enc;
}
float decodeFloat(vec2 v){
    return dot(v,vec2(1.0,1.0/255.0));
}
void _ac_main(){
    vec2 imgSize=(acScreenSize);
    float radius2=radius*length(imgSize)/length(vec2(1024,1024));
    int from=-int(max(1.0,radius2));
    int to=int(max(1.0,radius2));
    float px=(1.0/imgSize.x);
    float py=(1.0/imgSize.y);
    if(1==0){
        float nearestLeft=16383.0;
        float nearestRight=16383.0;
        {
            int i=from;
            for(int _ac_l1=0; _ac_l1<1024; _ac_l1++){
                if(_ac_l1>0){
                    i++;
                }
                if(!(i<0))break;
                {
                    float x=float(i);
                    vec4 sample_=_ac_tex(vec2(acScreenNorm.s+x*(px/1.0),acScreenNorm.t));
                    float dist=sample_.a<0.003?abs(x):radius2*2.0;
                    nearestLeft=min(nearestLeft,dist);
                }
            }
        }
        {
            int i=0;
            for(int _ac_l2=0; _ac_l2<1024; _ac_l2++){
                if(_ac_l2>0){
                    i++;
                }
                if(!(i<to))break;
                {
                    float x=float(i);
                    vec4 sample_=_ac_tex(vec2(acScreenNorm.s+x*(px/1.0),acScreenNorm.t));
                    float dist=sample_.a<0.003?abs(x):radius2*2.0;
                    nearestRight=min(nearestRight,dist);
                }
            }
        }
        _ac_out=vec4(encodeFloat(nearestLeft/16383.0),encodeFloat(nearestRight/16383.0));
    }
    else {
        float as=angle_s*0.0174533;
        float ad=angle_d*0.0174533;
        vec3 light_s=vec3(cos(as),-sin(as),-elevation.y);
        vec3 light_d=vec3(cos(ad),-sin(ad),-elevation.x);
        float nearestTopLeft=16383.0;
        float nearestTopRight=16383.0;
        float nearestBottomLeft=16383.0;
        float nearestBottomRight=16383.0;
        {
            int i=from;
            for(int _ac_l3=0; _ac_l3<1024; _ac_l3++){
                if(_ac_l3>0){
                    i++;
                }
                if(!(i<0))break;
                {
                    float y=float(i);
                    vec4 sample_=_ac_tex_b0(vec2(acScreenNorm.s,acScreenNorm.t+y*(py/1.0)));
                    float nearestLeft=decodeFloat(sample_.rg)*16383.0;
                    float nearestRight=decodeFloat(sample_.ba)*16383.0;
                    float ydist=abs(y);
                    float ldist=length(vec2(nearestLeft,ydist));
                    float rdist=length(vec2(nearestRight,ydist));
                    nearestBottomLeft=min(nearestBottomLeft,ldist);
                    nearestBottomRight=min(nearestBottomRight,rdist);
                }
            }
        }
        {
            int i=0;
            for(int _ac_l4=0; _ac_l4<1024; _ac_l4++){
                if(_ac_l4>0){
                    i++;
                }
                if(!(i<to))break;
                {
                    float y=float(i);
                    vec4 sample_=_ac_tex_b0(vec2(acScreenNorm.s,acScreenNorm.t+y*(py/1.0)));
                    float nearestLeft=decodeFloat(sample_.rg)*16383.0;
                    float nearestRight=decodeFloat(sample_.ba)*16383.0;
                    float ydist=abs(y);
                    float ldist=length(vec2(nearestLeft,ydist));
                    float rdist=length(vec2(nearestRight,ydist));
                    nearestTopLeft=min(nearestTopLeft,ldist);
                    nearestTopRight=min(nearestTopRight,rdist);
                }
            }
        }
        float nearestInside=nearestTopRight;
        vec4 original=_ac_tex(acScreenNorm.st);
        nearestTopLeft=sk_smoothstep(0.0,1.0,nearestTopLeft/(radius2/1.0));
        nearestTopRight=sk_smoothstep(0.0,1.0,nearestTopRight/(radius2/1.0));
        nearestBottomLeft=sk_smoothstep(0.0,1.0,nearestBottomLeft/(radius2/1.0));
        nearestBottomRight=sk_smoothstep(0.0,1.0,nearestBottomRight/(radius2/1.0));
        vec3 bl=vec3(-1.0,-1.0,-1.0)*nearestBottomLeft;
        vec3 br=vec3(1.0,-1.0,-1.0)*nearestBottomRight;
        vec3 tl=vec3(-1.0,1.0,-1.0)*nearestTopLeft;
        vec3 tr=vec3(1.0,1.0,-1.0)*nearestTopRight;
        vec3 v=(bl+br+tl+tr)/4.0;
        float lum_s=sk_pow(dot(normalize(v),normalize(light_s)),spec);
        float lum_d=dot(normalize(v),normalize(light_d));
        vec4 lit_color_s=color_s*lum_s*intensity.y*original.a;
        vec4 lit_color_d=color_d*lum_d*intensity.x*original.a;
        vec4 result=original;
        result=lit_color_d+result*(1.0-lit_color_d.a);
        result=lit_color_s+result*(1.0-lit_color_s.a);
        _ac_out=result;
    }
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    acScreenNorm = _ac_norm(_ac_p);
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    radius = p_radius;
    angle_d = degrees(p_angle_d);
    angle_s = degrees(p_angle_s);
    intensity = p_intensity;
    elevation = p_elevation;
    spec = p_spec;
    color_d = p_color_d;
    color_s = p_color_s;
    iter = p_iter;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = (p_iter >= 2.5) ? sk_main(sk_coord) : textureLod(fb1, uv, 0.0);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
