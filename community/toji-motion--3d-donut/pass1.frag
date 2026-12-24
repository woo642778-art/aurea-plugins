// 3D Donut - ported to AUREA GLSL from SkSL.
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
float spinX;
float spinY;
float thickness;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }





vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acScreenNorm = vec2(0);
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
const float PI=3.14159265;
mat3 mrotX(float a){
    float s=sin(a),c=cos(a);
    return mat3(1.0,0.0,0.0,0.0,c,-s,0.0,s,c);
}
mat3 mrotY(float a){
    float s=sin(a),c=cos(a);
    return mat3(c,0.0,s,0.0,1.0,0.0,-s,0.0,c);
}
mat3 mrotZ(float a){
    float s=sin(a),c=cos(a);
    return mat3(c,-s,0.0,s,c,0.0,0.0,0.0,1.0);
}
float sdTorus(vec3 p,float R,float r){
    vec2 q=vec2(length(p.xz)-R,p.y);
    return length(q)-r;
}
void _ac_main(){
    vec2 uv=(acScreenNorm*2.0-1.0);
    float asp=acScreenSize.x/acScreenSize.y;
    uv.x*=asp;
    mat3 R=mrotX(radians(spinX))*mrotY(radians(spinY));
    vec3 ro=vec3(0.0,0.0,-3.0);
    vec3 rd=normalize(vec3(uv,2.0));
    float t=0.0;
    float hit=-1.0;
    vec3 pos = vec3(0);
    for(int i=0; i<48; i++){
        pos=ro+rd*t;
        vec3 pr=R*pos;
        float d=sdTorus(pr,1.0,thickness);
        if(d<0.002){
            hit=1.0;
            break;
        }
        t+=d;
        if(t>6.0)break;
    }
    if(hit<0.0){
        _ac_out=vec4(0.0);
        return;
    }
    vec3 pr=R*pos;
    vec2 e=vec2(0.002,0.0);
    vec3 nrm=normalize(vec3(sdTorus(pr+e.xyy,1.0,thickness)-sdTorus(pr-e.xyy,1.0,thickness),sdTorus(pr+e.yxy,1.0,thickness)-sdTorus(pr-e.yxy,1.0,thickness),sdTorus(pr+e.yyx,1.0,thickness)-sdTorus(pr-e.yyx,1.0,thickness)));
    float u=0.5+atan(pr.z,pr.x)/(2.0*PI);
    float v=0.5+atan(pr.y,length(pr.xz)-1.0)/(2.0*PI);
    vec4 col=_ac_tex(fract(vec2(u,v)));
    vec3 L=normalize(vec3(-0.5,0.7,-0.6));
    float diff=clamp(dot(nrm,L),0.0,1.0);
    float spec=sk_pow(clamp(dot(reflect(rd,nrm),L),0.0,1.0),24.0);
    _ac_out=vec4(col.rgb*(0.35+0.8*diff)+spec*0.6,1.0);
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
    spinX = degrees(p_spinX);
    spinY = degrees(p_spinY);
    thickness = p_thickness;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
