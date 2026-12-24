// Tanryu 3D Typography - ported to AUREA GLSL from SkSL.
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
vec4 sk_b0(vec2 p) { return textureLod(t0_b0, p / aurea.region.zw, 0.0); }
vec4 screen;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
mat3 orient;
float rotate_x;
float rotate_y;
float rotate_z;
float widthRatio;
float heightRatio;
float depth;
float position_x;
float position_y;
float position_z;
float scale;
vec4 interiorColor;
float interiorBlend;
vec4 fadeColor;
float fadeBlend;
int shadingType;
float lightIntensity;
float shine;
float spec;
float ambient;
vec4 lightColor;
vec2 lightDir;
float lightDepth;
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























mat4 rotateAndOrient = mat4(0);
vec4 _ac_out = vec4(0);
vec2 acScreenSize = vec2(0);
vec2 acLayerSize = vec2(0);
vec2 acLayerNorm = vec2(0);
mat4 acLayerToScreen = mat4(0);
mat4 transpose4(mat4 m) { return mat4(m[0][0], m[1][0], m[2][0], m[3][0], m[0][1], m[1][1], m[2][1], m[3][1], m[0][2], m[1][2], m[2][2], m[3][2], m[0][3], m[1][3], m[2][3], m[3][3]); }
vec2 _ac_norm(vec2 p) { return vec2(p.x / screen.z, 1.0 - (p.y / screen.w)); }
vec2 _ac_pixel(vec2 uv) { return vec2(uv.x, 1.0 - uv.y) * screen.zw; }
vec4 _ac_tex(vec2 uv) { return vec4(sk_image(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec4 _ac_tex_b0(vec2 uv) { return vec4(sk_b0(screen.xy + clamp(_ac_pixel(uv), vec2(0.5), screen.zw - 0.5))); }
vec2 _ac_layerToNorm(vec2 uv) { vec3 a = fromLayer * vec3(vec2(uv.x, 1.0 - uv.y) * layer, 1.0); return _ac_norm(a.xy / a.z - screen.xy); }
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
    rotateAndOrient=_ac_orient*rz*rx*ry;
}
float sdBox(vec3 p,vec3 b){
    vec3 d=abs(p)-b;
    return length(max(d,0.0))+min(max(d.x,max(d.y,d.z)),0.0);
}
mat2 rot(float a){
    float c=cos(a);
    float s=sin(a);
    return mat2(c,-s,s,c);
}
vec2 l2s(vec2 v){
    return (vec4(v,0.0,1.0)*acLayerToScreen).xy;
}
vec2 sdExtrude(vec3 p,vec3 r,vec3 rd){
    vec2 st=(((p.xy/r.xy)*vec2(1.0,1.0))+1.0)/2.0;
    vec4 texColor=_ac_tex(l2s(st));
    vec4 blurColor=_ac_tex_b0(l2s(st));
    float t=max(sk_saturate(blurColor.a*2.0),texColor.a);
    float z=((p.z/r.z)+1.0)/2.0;
    float maxdim=length(r);
    float td=(1.0-t)*(maxdim*2.0*(1.0+0.1))/MAX_ITER;
    return vec2(max(td,sdBox(p,r*vec3(2.0,2.0,1.0))),z);
}
vec2 dist(vec3 p,vec3 rd){
    p=p-(vec3(position_x,position_y,position_z)/100.0);
    p=(vec4(p,1.0)*rotateAndOrient).xyz;
    return sdExtrude(p,vec3((widthRatio*0.5*acLayerSize.x/max(acLayerSize.x,acLayerSize.y)),(heightRatio*0.5*acLayerSize.y/max(acLayerSize.x,acLayerSize.y)),depth),rd);
}
vec2 march(vec3 ro,vec3 rd){
    float d=0.0;
    float dz=-1.0;
    {
        int i=0;
        for(int _ac_l1=0; _ac_l1<802; _ac_l1++){
            if(_ac_l1>0){
                i++;
            }
            if(!(i<int(MAX_ITER)))break;
            {
                vec3 p=ro+rd*d;
                vec2 dinf=dist(p,rd);
                float dd=dinf.x;
                d+=dd;
                if(dd<0.0000001||d>10000.0){
                    dz=dinf.y;
                    break;
                }
            }
        }
    }
    return vec2(d,dz);
}
mat4 rotationAxisAngle(vec3 v,float angle){
    float s=sin(angle);
    float c=cos(angle);
    float ic=1.0-c;
    return mat4(v.x*v.x*ic+c,v.y*v.x*ic-s*v.z,v.z*v.x*ic+s*v.y,0.0,v.x*v.y*ic+s*v.z,v.y*v.y*ic+c,v.z*v.y*ic-s*v.x,0.0,v.x*v.z*ic-s*v.y,v.y*v.z*ic+s*v.x,v.z*v.z*ic+c,0.0,0.0,0.0,0.0,1.0);
}
mat4 vecToVec(vec3 from,vec3 to){
    vec3 w=cross(normalize(from),normalize(to));
    vec3 axis=normalize(w);
    float angle=asin(length(w));
    return rotationAxisAngle(axis,angle);
}
vec3 calcNormal(vec3 p,vec3 rd){
    float d=dist(p,rd).x;
    vec2 e=vec2(0.01,0.0);
    return normalize(d-vec3(dist(p-e.xyy,rd).x,dist(p-e.yxy,rd).x,dist(p-e.yyx,rd).x));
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
        float ds=max(max((widthRatio*0.5*acLayerSize.x/max(acLayerSize.x,acLayerSize.y)),(heightRatio*0.5*acLayerSize.y/max(acLayerSize.x,acLayerSize.y))),depth)*2.5;
        float dd=1.0-((d-(vec3(position_x,position_y,position_z)/100.0).z+ds/2.0)/ds);
        result=vec4(dd,dd,dd,1.0)*a;
    }
    else if(shadingType==4){
        result=vec4((n/2.0)+0.5,1.0)*a;
    }
    else if(shadingType==5){
        float ds=max(max((widthRatio*0.5*acLayerSize.x/max(acLayerSize.x,acLayerSize.y)),(heightRatio*0.5*acLayerSize.y/max(acLayerSize.x,acLayerSize.y))),depth)*2.5;
        float dd=1.0-((d-(vec3(position_x,position_y,position_z)/100.0).z+ds/2.0)/ds);
        result=vec4(((n/2.0)+0.5)*dd,1.0)*a;
    }
    return result;
}
void _ac_main(){
    vec2 st=acLayerNorm;
    st-=0.5;
    if(acLayerSize.x<acLayerSize.y){
        st.x*=acLayerSize.x/acLayerSize.y;
    }
    else {
        st.y*=acLayerSize.y/acLayerSize.x;
    }
    st/=scale;
    st/=5.8;
    vec3 ro=vec3(0.0,1.0,-1.0);
    vec3 rd=normalize(vec3(st,1.0));
    vec2 dinf=march(ro,rd);
    float d=dinf.x;
    float dz=dinf.y;
    vec3 p=ro+rd*d;
    vec3 n=calcNormal(p,rd);
    vec3 nn=n;
    float l=lighting(p,n);
    vec4 localCoord=vec4(p-(vec3(position_x,position_y,position_z)/100.0),1.0);
    n=(vec4(n,0.0)*rotateAndOrient).xyz;
    localCoord*=rotateAndOrient;
    vec4 pp=localCoord;
    vec4 qq=pp*(vecToVec(n,pp.xyz*vec3(0.0,1.0,0.0)));
    pp/=vec4((widthRatio*0.5*acLayerSize.x/max(acLayerSize.x,acLayerSize.y)),(heightRatio*0.5*acLayerSize.y/max(acLayerSize.x,acLayerSize.y)),depth,1.0);
    vec2 texCoord = vec2(0);
    float a = 0.0;
    texCoord=(pp.xy+1.0)/2.0;
    a=(widthRatio*0.5*acLayerSize.x/max(acLayerSize.x,acLayerSize.y))<0.0105||(heightRatio*0.5*acLayerSize.y/max(acLayerSize.x,acLayerSize.y))<0.0105?0.0:1.0;
    vec2 tc=l2s(texCoord);
    vec4 baseColor=_ac_tex(tc);
    vec4 blurColor=_ac_tex_b0(tc);
    vec4 texColor = vec4(0);
    if(blurColor.a>baseColor.a&&blurColor.a>0.25){
        texColor=blurColor/blurColor.a;
    }
    else if(baseColor.a>0.25){
        texColor=baseColor/baseColor.a;
    }
    else {
        texColor=baseColor;
    }
    if(dz>0.001&&dz<0.999){
        if(interiorBlend>0.0){
            texColor=mix(texColor,interiorColor*texColor.a,interiorBlend);
        }
        if(fadeBlend>0.0){
            texColor=mix(texColor,fadeColor*texColor.a,fadeBlend*dz);
        }
    }
    _ac_out=applyShading(texColor,p,nn,d)*a;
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
    _ac_orient = transpose4(_ac_orient);
    _ac_vert();
    _ac_out = vec4(0.0);
    _ac_main();
    return vec4(clamp(_ac_out, 0.0, 1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    orient = mat3(1.0);
    rotate_x = degrees(p_rotate_x);
    rotate_y = degrees(p_rotate_y);
    rotate_z = degrees(p_rotate_z);
    widthRatio = p_widthRatio;
    heightRatio = p_heightRatio;
    depth = p_depth;
    position_x = p_position_x;
    position_y = p_position_y;
    position_z = p_position_z;
    scale = p_scale;
    interiorColor = p_interiorColor;
    interiorBlend = p_interiorBlend;
    fadeColor = p_fadeColor;
    fadeBlend = p_fadeBlend;
    shadingType = int(floor(p_shadingType + 0.5));
    lightIntensity = p_lightIntensity;
    shine = p_shine;
    spec = p_spec;
    ambient = p_ambient;
    lightColor = p_lightColor;
    lightDir = p_lightDir;
    lightDepth = p_lightDepth;
    MAX_ITER = p_MAX_ITER;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
