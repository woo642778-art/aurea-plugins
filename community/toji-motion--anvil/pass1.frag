// Anvil - ported to AUREA GLSL from SkSL.
// Source: Toji Motion and Tanryu, collected by anxyis. Licence: GPL-3.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

float mkFlip;
vec4 sk_image(vec2 p) { return sk_layer(p); }
vec4 screen;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
mat3 orient;
float rotate_x;
float rotate_y;
float rotate_z;
float size_;
float height;
float rounding;
float position_x;
float position_y;
float position_z;
float scale;
int shadingType;
float lightIntensity;
float shine;
float spec;
float ambient;
vec4 lightColor;
vec2 lightDir;
float lightDepth;
float mirror_on;
float texRepeatX;
float texRepeatY;
float texAngle;
float texCrop;
float texTwirl;
vec2 texOffset;
float MAX_ITER;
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







mat4 _ac_orient = mat4(0);


























mat4 invOrient = mat4(0);
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acLayerSize = vec2(0);
vec2 acLayerNorm = vec2(0);
mat4 acLayerToScreen = mat4(0);
mat4 transpose4(mat4 m) { return mat4(m[0][0], m[1][0], m[2][0], m[3][0], m[0][1], m[1][1], m[2][1], m[3][1], m[0][2], m[1][2], m[2][2], m[3][2], m[0][3], m[1][3], m[2][3], m[3][3]); }
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec2 _ac_layerToNorm(vec2 uv) { vec3 a = fromLayer * vec3(vec2(uv.x, 1.0 - uv.y) * layer, 1.0); return _ac_norm(a.xy / a.z - screen.xy); }
mat4 _acv_inverse(in mat4 m){
    return mat4(m[0][0],m[1][0],m[2][0],0.0,m[0][1],m[1][1],m[2][1],0.0,m[0][2],m[1][2],m[2][2],0.0,-dot(m[0].xyz,m[3].xyz),-dot(m[1].xyz,m[3].xyz),-dot(m[2].xyz,m[3].xyz),1.0);
}
mat4 _acv_rotationAxisAngle(vec3 v,float angle){
    float s=sin(angle);
    float c=cos(angle);
    float ic=1.0-c;
    return mat4(v.x*v.x*ic+c,v.y*v.x*ic-s*v.z,v.z*v.x*ic+s*v.y,0.0,v.x*v.y*ic+s*v.z,v.y*v.y*ic+c,v.z*v.y*ic-s*v.x,0.0,v.x*v.z*ic-s*v.y,v.y*v.z*ic+s*v.x,v.z*v.z*ic+c,0.0,0.0,0.0,0.0,1.0);
}
void _ac_vert(){
    vec3 r=vec3(rotate_x,rotate_y,rotate_z)*0.0174533;
    mat4 rx=_acv_rotationAxisAngle(vec3(1.0,0.0,0.0),r.x);
    mat4 ry=_acv_rotationAxisAngle(vec3(0.0,1.0,0.0),r.y);
    mat4 rz=_acv_rotationAxisAngle(vec3(0.0,0.0,1.0),r.z);
    invOrient=_ac_orient*rz*rx*ry;
}
float opSU(float a,float b,float k){
    float h=clamp(0.5+0.5*(b-a)/k,0.0,1.0);
    return mix(b,a,h)-k*h*(1.0-h);
}
float opSS(float a,float b,float k){
    float h=clamp(0.5-0.5*(b+a)/k,0.0,1.0);
    return mix(b,-a,h)+k*h*(1.0-h);
}
float opSI(float a,float b,float k){
    float h=clamp(0.5-0.5*(b-a)/k,0.0,1.0);
    return mix(b,a,h)+k*h*(1.0-h);
}
float sdSphere(vec3 p,float r){
    return length(p)-r;
}
float sdBox(vec3 p,vec3 b){
    vec3 q=abs(p)-b;
    return length(max(q,0.0))+min(max(q.x,max(q.y,q.z)),0.0);
}
float sdRoundBox(vec3 p,vec3 b,float r){
    vec3 q=abs(p)-b;
    return length(max(q,0.0))+min(max(q.x,max(q.y,q.z)),0.0)-r;
}
float sdCapsule(vec3 p,vec3 a,float h,float r){
    p-=a;
    p.y-=clamp(p.y,-h,h);
    return length(p)-r;
}
float sdCappedCone(vec3 p,float h,float r1,float r2){
    vec2 q=vec2(length(p.xz),p.y);
    vec2 k1=vec2(r2,h);
    vec2 k2=vec2(r2-r1,2.0*h);
    vec2 ca=vec2(q.x-min(q.x,(q.y<0.0)?r1:r2),abs(q.y)-h);
    vec2 cb=q-k1+k2*clamp(dot(k1-q,k2)/dot(k2,k2),0.0,1.0);
    float s=(cb.x<0.0&&ca.y<0.0)?-1.0:1.0;
    return s*sqrt(min(dot(ca,ca),dot(cb,cb)));
}
float sdRoundCone(vec3 p,float r1,float r2,float h){
    vec2 q=vec2(length(p.xz),p.y);
    float b=(r1-r2)/h;
    float a=sqrt(max(1.0-b*b,0.0));
    float k=dot(q,vec2(-b,a));
    if(k<0.0)return length(q)-r1;
    if(k>a*h)return length(q-vec2(0.0,h))-r2;
    return dot(q,vec2(a,b))-r1;
}
float sdCappedCyl(vec3 p,float r,float h){
    vec2 d=abs(vec2(length(p.xz),p.y))-vec2(r,h);
    return min(max(d.x,d.y),0.0)+length(max(d,0.0));
}
float sdRoundedCyl(vec3 p,float r,float rb,float h){
    vec2 d=vec2(length(p.xz)-(r-rb),abs(p.y)-(h-rb));
    return min(max(d.x,d.y),0.0)+length(max(d,0.0))-rb;
}
float sdNgon(vec3 p,float r,float h,float n){
    float ang=atan(p.z,p.x);
    float seg=6.2831853/n;
    float a=mod(ang,seg)-seg*0.5;
    float rr=length(p.xz);
    float poly=rr*cos(a)-r;
    vec2 d=vec2(poly,abs(p.y)-h);
    return min(max(d.x,d.y),0.0)+length(max(d,0.0));
}
float sdOcta(vec3 p,float s){
    p=abs(p);
    float m=p.x+p.y+p.z-s;
    vec3 q = vec3(0);
    if(3.0*p.x<m)q=p.xyz;
    else if(3.0*p.y<m)q=p.yzx;
    else if(3.0*p.z<m)q=p.zxy;
    else return m*0.57735027;
    float k=clamp(0.5*(q.z-q.y+s),0.0,s);
    return length(vec3(q.x,q.y-s+k,q.z-k));
}
float sdTetra(vec3 p,float s){
    return (max(abs(p.x+p.y)-p.z,abs(p.x-p.y)+p.z)-s)/1.7320508;
}
float sdCutSphere(vec3 p,float r,float h){
    float w=sqrt(max(r*r-h*h,0.0));
    vec2 q=vec2(length(p.xz),p.y);
    float s=max((h-r)*q.x*q.x+w*w*(h+r-2.0*q.y),h*q.x-w*q.y);
    return (s<0.0)?length(q)-r:(q.x<w)?h-q.y:length(q-vec2(w,h));
}
float sdCappedTorus(vec3 p,vec2 sc,float ra,float rb){
    p.x=abs(p.x);
    float k=(sc.y*p.x>sc.x*p.y)?dot(p.xy,sc):length(p.xy);
    return sqrt(max(dot(p,p)+ra*ra-2.0*ra*k,0.0))-rb;
}
float sdLink(vec3 p,float le,float r1,float r2){
    vec3 q=vec3(p.x,max(abs(p.y)-le,0.0),p.z);
    return length(vec2(length(q.xy)-r1,q.z))-r2;
}
float sdEllipsoid(vec3 p,vec3 r){
    float k0=length(p/r);
    float k1=length(p/(r*r));
    return k0*(k0-1.0)/max(k1,1e-6);
}
vec3 rotY3(vec3 p,float a){
    float s=sin(a),c=cos(a);
    return vec3(p.x*c-p.z*s,p.y,p.x*s+p.z*c);
}
float dist(vec3 p){
    float d=100000000.0;
    p=p-(vec3(position_x,position_y,position_z)/100.0);
    p=(vec4(p,1.0)*invOrient).xyz;
    float base=sdRoundBox(p-vec3(0.0,-0.6*size_,0.0),vec3(size_,0.3*size_,0.6*size_),0.1*size_);
    float top=sdRoundBox(p-vec3(0.0,0.4*size_,0.0),vec3(1.3*size_,0.3*size_,0.5*size_),0.1*size_);
    float neck=sdBox(p,vec3(0.5*size_,0.5*size_,0.4*size_));
    d=min(d,opSU(opSU(base,top,0.1*size_),neck,0.1*size_));
    return d;
}
float march(vec3 ro,vec3 rd){
    float d=0.0;
    {
        int i=0;
        for(int _ac_l1=0; _ac_l1<202; _ac_l1++){
            if(_ac_l1>0){
                i++;
            }
            if(!(i<int(MAX_ITER)))break;
            {
                vec3 p=ro+rd*d;
                float dd=dist(p);
                d+=dd;
                if(dd<0.00001||d>1000.0)break;
            }
        }
    }
    return d;
}
vec3 calcNormal(vec3 p){
    float d=dist(p);
    vec2 e=vec2(0.01,0.0);
    return normalize(d-vec3(dist(p-e.xyy),dist(p-e.yxy),dist(p-e.yyx)));
}
float lighting(vec3 p,vec3 n){
    vec3 lightPos=vec3(lightDir.x/2.0,-lightDir.y/2.0,-lightDepth*2.0);
    vec3 l=normalize(lightPos-p);
    return dot(n,l);
}
float directionalLighting(vec3 p,vec3 n){
    vec3 lightPos=vec3(lightDir.x/2.0,-lightDir.y/2.0,-lightDepth*2.0);
    vec3 l=normalize(lightPos);
    return dot(n,l);
}
vec4 applyShading(vec4 texColor,vec3 p,vec3 n,float d){
    vec4 result=vec4(0.0);
    float a=sk_smoothstep(30.0,9.0,d);
    a*=sk_smoothstep(0.3,0.2,n.z);
    if(shadingType==0){
        result=texColor*a;
    }
    else if(shadingType==1){
        float l=lighting(p,n);
        vec3 tc=texColor.rgb;
        vec3 surface=tc*ambient+tc*lightColor.rgb*l*(1.0-ambient);
        surface*=lightIntensity;
        float s=sk_pow(l,spec);
        surface=mix(surface*(1.0-shine*0.1),vec3(1.0),shine*s);
        result=vec4(surface,texColor.a)*a;
    }
    else if(shadingType==2){
        float l=directionalLighting(p,n);
        vec3 tc=texColor.rgb;
        vec3 surface=tc*ambient+tc*lightColor.rgb*l*(1.0-ambient);
        surface*=lightIntensity;
        float s=sk_pow(l,spec);
        surface=mix(surface*(1.0-shine*0.1),vec3(1.0),shine*s);
        result=vec4(surface,texColor.a)*a;
    }
    else if(shadingType==3){
        float dd=1.0-((d-(vec3(position_x,position_y,position_z).z/100.0)+size_+size_)/((size_*4.0)));
        result=vec4(dd,dd,dd,1.0)*a;
    }
    else if(shadingType==4){
        result=vec4((n/2.0)+0.5,1.0)*a;
    }
    else if(shadingType==5){
        float dd=1.0-((d-(vec3(position_x,position_y,position_z).z/100.0)+size_+size_)/((size_*4.0)));
        result=vec4(((n/2.0)+0.5)*dd,1.0)*a;
    }
    return result;
}
vec2 mapTexture(vec2 texCoord){
    float texRad=texAngle*0.0174533;
    float texCos=cos(texRad);
    float texSin=sin(texRad);
    mat2 texRot=mat2(texCos,-texSin,texSin,texCos);
    float texTwirlRad=texTwirl*0.0174533;
    float texTwirlCos=cos(texTwirlRad);
    float texTwirlSin=sin(texTwirlRad);
    mat2 texTwirlRot=mat2(texTwirlCos,-texTwirlSin,texTwirlSin,texTwirlCos);
    vec2 texScaleVec=vec2(1.0/texRepeatX,1.0/texRepeatY);
    texCoord*=texRot;
    texCoord+=texOffset/1000.0;
    texCoord/=texScaleVec;
    if((mirror_on>0.5)){
        texCoord=abs(mod(texCoord,2.0)-1.0);
    }
    else {
        texCoord=mod(texCoord,1.0);
    }
    texCoord-=0.5;
    texCoord=texCoord*(1.0-5.0/acScreenSize);
    texCoord*=texCrop;
    texCoord*=texTwirlRot;
    texCoord+=0.5;
    return texCoord;
}
void _ac_main(){
    vec2 st=acLayerNorm;
    st-=0.5;
    st.x*=acLayerSize.x/acLayerSize.y;
    st/=scale;
    vec3 ro=vec3(0.0,1.0,-1.0);
    vec3 rd=normalize(vec3(st,1.0));
    float d=march(ro,rd);
    vec3 p=ro+rd*d;
    vec3 n=calcNormal(p);
    vec3 nn=n;
    float l=lighting(p,n);
    vec4 localCoord=vec4(p-(vec3(position_x,position_y,position_z)/100.0),1.0);
    n=(vec4(n,1.0)*invOrient).xyz;
    localCoord*=invOrient;
    vec4 pp=localCoord;
    vec3 lp=pp.xyz/size_;
    vec3 an=abs(n);
    vec2 texCoord = vec2(0);
    if(an.x>=an.y&&an.x>=an.z)texCoord=vec2(-lp.z,lp.y);
    else if(an.y>=an.z)texCoord=vec2(lp.x,mkFlip>0.5?-lp.z:lp.z);
    else texCoord=vec2(lp.x,lp.y);
    texCoord=texCoord*0.5+0.5;
    texCoord=mapTexture(texCoord);
    vec4 texColor=_ac_tex((vec4(texCoord,0.0,1.0)*acLayerToScreen).xy);
    _ac_out=applyShading(texColor,p,nn,d);
}
vec4 sk_main(vec2 coord) {
    vec2 _ac_p = coord - screen.xy;
    acScreenSize = screen.zw;
    vec3 _ac_c = fromLayer * vec3(layer * 0.5, 1.0);
    vec2 _ac_scale = vec2(length(fromLayer[0].xy), length(fromLayer[1].xy));
    acLayerSize = layer * _ac_scale;
    vec3 _ac_w = toLayer * vec3(coord, 1.0);
    acLayerNorm = (_ac_w.xy / _ac_w.z) / max(layer, vec2(1.0));
    acLayerNorm.y = 1.0 - acLayerNorm.y;
    vec2 _ac_o = _ac_layerToNorm(vec2(0.0));
    vec2 _ac_ex = _ac_layerToNorm(vec2(1.0, 0.0)) - _ac_o;
    vec2 _ac_ey = _ac_layerToNorm(vec2(0.0, 1.0)) - _ac_o;
    acLayerToScreen = mat4(_ac_ex.x, _ac_ey.x, 0.0, _ac_o.x, _ac_ex.y, _ac_ey.y, 0.0, _ac_o.y, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0);
    _ac_orient = mat4(vec4(orient[0], 0.0), vec4(orient[1], 0.0), vec4(orient[2], 0.0), vec4(0.0, 0.0, 0.0, 1.0));
    _ac_orient = _ac_orient * mat4(vec4(1.0, 0.0, 0.0, 0.0), vec4(0.0, 0.525322, 0.8509035, 0.0), vec4(0.0, -0.8509035, 0.525322, 0.0), vec4(0.0, 0.0, 0.0, 1.0));
    _ac_orient = transpose4(_ac_orient);
    _ac_vert();
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    mkFlip = p_mkFlip;
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    orient = mat3(1.0);
    rotate_x = degrees(p_rotate_x);
    rotate_y = degrees(p_rotate_y);
    rotate_z = degrees(p_rotate_z);
    size_ = p_size;
    height = p_height;
    rounding = p_rounding;
    position_x = p_position_x;
    position_y = p_position_y;
    position_z = p_position_z;
    scale = p_scale;
    shadingType = int(floor(p_shadingType + 0.5));
    lightIntensity = p_lightIntensity;
    shine = p_shine;
    spec = p_spec;
    ambient = p_ambient;
    lightColor = p_lightColor;
    lightDir = p_lightDir;
    lightDepth = p_lightDepth;
    mirror_on = p_mirror_on;
    texRepeatX = p_texRepeatX;
    texRepeatY = p_texRepeatY;
    texAngle = degrees(p_texAngle);
    texCrop = p_texCrop;
    texTwirl = degrees(p_texTwirl);
    texOffset = p_texOffset;
    MAX_ITER = p_MAX_ITER;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
