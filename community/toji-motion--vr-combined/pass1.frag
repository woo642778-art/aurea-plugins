// VR Combined - ported to AUREA GLSL from SkSL.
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
mat3 orient;
float rotate_x;
float rotate_y;
float rotate_z;
float flatten_on;
float dist;
float w;
float h;
mat4 _ac_orient = mat4(0);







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
mat4 rotationAxisAngle(vec3 v,float angle){
    float s=sin(angle);
    float c=cos(angle);
    float ic=1.0-c;
    return mat4(v.x*v.x*ic+c,v.y*v.x*ic-s*v.z,v.z*v.x*ic+s*v.y,0.0,v.x*v.y*ic+s*v.z,v.y*v.y*ic+c,v.z*v.y*ic-s*v.x,0.0,v.x*v.z*ic-s*v.y,v.y*v.z*ic+s*v.x,v.z*v.z*ic+c,0.0,0.0,0.0,0.0,1.0);
}
vec2 l2s(vec2 v){
    return (vec4(v,0.0,1.0)*acLayerToScreen).xy;
}
float hfovDegrees=120.0;
float vfovDegrees=60.0;
void _ac_main(){
    vec2 st=acLayerNorm;
    if((flatten_on>0.5)==false){
        float lon=st.x*3.14159265358979323846*2.0;
        float lat=asin((st.y-0.5)*2.0);
        vec3 xyz=vec3(cos(lon)*cos(lat),sin(lon)*cos(lat),sin(lat));
        vec3 r=vec3(rotate_x,rotate_y,rotate_z)*0.0174533;
        mat4 rx=rotationAxisAngle(vec3(1.0,0.0,0.0),r.x);
        mat4 ry=rotationAxisAngle(vec3(0.0,1.0,0.0),r.y);
        mat4 rz=rotationAxisAngle(vec3(0.0,0.0,1.0),r.z);
        xyz=(vec4(xyz,0.0)*_ac_orient*rz*rx*ry).xyz;
        lat=asin(xyz.z);
        lon=atan(xyz.y,xyz.x);
        if(lon<0.0)lon+=(2.0*3.14159265358979323846);
        vec2 conv_uv=vec2(lon/(3.14159265358979323846*2.0),sin(lat)/2.0+0.5);
        float inside=step(0.0,st.x)*step(st.x,1.0)*step(0.0,st.y)*step(st.y,1.0);
        _ac_out=_ac_tex(l2s(conv_uv))*inside;
    }
    else {
        vec2 uv=st.xy*2.0-1.0;
        vec3 camDir=normalize(vec3(uv.xy*vec2(tan(0.5*hfovDegrees*0.01745329251994329576923690768489),tan(0.5*vfovDegrees*0.01745329251994329576923690768489)),1.0/dist));
        vec3 r=vec3(rotate_x,rotate_y,rotate_z)*0.0174533;
        mat4 rx=rotationAxisAngle(vec3(1.0,0.0,0.0),r.x);
        mat4 ry=rotationAxisAngle(vec3(0.0,1.0,0.0),r.y);
        mat4 rz=rotationAxisAngle(vec3(0.0,0.0,1.0),r.z);
        vec3 rd=(vec4(camDir,0.0)*_ac_orient*rz*rx*ry).xyz;
        vec2 cutting=vec2(0.0,0.0);
        vec2 imgSize=(acScreenSize);
        float asp_i=imgSize.y/imgSize.x;
        float asp_o=h/w;
        if(asp_i>asp_o){
            cutting.x=0.0;
            cutting.y=0.5*(1.0-asp_o/asp_i);
        }
        else {
            cutting.y=0.0;
            cutting.x=0.5*(1.0-(asp_i/asp_o));
        }
        vec2 conv_uv=vec2(atan(rd.z,rd.x)+3.14159265358979323846,acos(-rd.y))/vec2(2.0*3.14159265358979323846,3.14159265358979323846);
        float inside=step(cutting.x,st.x)*step(st.x,1.0-cutting.x)*step(cutting.y,st.y)*step(st.y,1.0-cutting.y);
        _ac_out=_ac_tex(l2s(conv_uv))*inside;
    }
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
    flatten_on = p_flatten_on;
    dist = p_dist;
    w = p_w;
    h = p_h;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
