// True Energy Beam - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion contributors. Licence: Apache-2.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return sk_layer(p); }
vec2 size;
vec2 layer;
mat3 toLayer;
mat3 fromLayer;
float time;
float startX;
float startY;
float endX;
float endY;
float width;
float energy;
vec4 readInput(vec2 uv){if(uv.x<0.0||uv.y<0.0||uv.x>1.0||uv.y>1.0)return vec4(0.0);return vec4(sk_image(uv * size));}
vec4 sk_main(vec2 coord){vec2 a=vec2(startX,startY),b=vec2(endX,endY),p=(coord / size);vec2 v=b-a;float h=clamp(dot(p-a,v)/max(dot(v,v),.00001),0.0,1.0);float d=length(p-a-v*h);float core=exp(-d*d/max(width*width,.000001)),halo=exp(-d/max(width*5.0,.0001))*.4;float g=clamp((core+halo)*energy,0.0,1.0);vec4 c=readInput(p);vec3 glow=mix(vec3(.1,.5,1.0),vec3(1.0),core)*g;return vec4(glow+c.rgb*(1.0-g),g+c.a*(1.0-g));}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    layer = aurea.layer.xy;
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    time = aurea.time.x;
    startX = p_startX;
    startY = p_startY;
    endX = p_endX;
    endY = p_endY;
    width = p_width;
    energy = p_energy;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
