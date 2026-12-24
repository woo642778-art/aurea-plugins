// Sapphire Texture - ported to AUREA GLSL from SkSL.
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
float pattern;
float scale;
float time;
float speed;
float angle;
float seed;
float detail;
float opacity;
vec4 dark;
vec4 light;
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




float hash2(vec2 p) {
    return fract(sin(dot(p,vec2(127.1, 311.7))) * 43758.5453);
}
float cellNoise(vec2 p) {
    vec2 i=floor(p), v=fract(p);
    v=v*v*(3.0-2.0*v);
    return mix(mix(hash2(i), hash2(i+vec2(1,0)),v.x),
               mix(hash2(i+vec2(0,1)), hash2(i+vec2(1,1)),v.x),v.y);
}
float fractal(vec2 p) {
    return .56*cellNoise(p)+.28*cellNoise(mat2(1.4,1.3,-1.3,1.4)*p+1.23)+.16*cellNoise(p*4.17+13.8);
}
float voronoi(vec2 p) {
    vec2 i=floor(p), f=fract(p);
    float d=4.0;
    for (int y=-1; y<=1; ++y) {
        for (int x=-1; x<=1; ++x) {
            vec2 offset=vec2(float(x),float(y));
            vec2 jitter=vec2(hash2(i+offset),hash2(i+offset+17.3));
            vec2 delta=offset+jitter-f;
            d=min(d,dot(delta,delta));
        }
    }
    return sqrt(d);
}
vec2 turn(vec2 p,float angle) {
    float a=radians(angle), s=sin(a), c=cos(a);
    return vec2(p.x*c-p.y*s,p.x*s+p.y*c);
}
vec4 sk_main(vec2 p) {
    vec4 src=sk_image(p);
    if (src.a <= .0001) return src;
    vec2 uv=turn((p-size/2.0)/max(1.0,size.y),angle);
    vec2 q=uv*scale+seed;
    float t=time*speed;
    float n=0.0;
    if (pattern<.5) n=1.0-min(1.0,voronoi(q));
    else if (pattern<1.5) n=.5+.5*sin(atan(uv.y,uv.x)*5.0+length(uv)*scale*7.0+t);
    else if (pattern<2.5) n=.5+.5*sin(q.x+t+3.0*fractal(q+t*.3));
    else if (pattern<3.5) n=abs(sin(q.x+cos(q.y+t)+.1*sin(q.y*4.0)));
    else if (pattern<4.5) n=1.0-sk_smoothstep(.02,.09,abs(length(fract(q)-.5)-.33));
    else if (pattern<5.5) n=hash2(floor(q*11.0+t));
    else if (pattern<6.5) n=.5+.25*(cos(q.x*5.0)+cos((q.x+.13*q.y)*5.2+t));
    else if (pattern<7.5) n=sk_pow(1.0-min(1.0,voronoi(q)),2.0)+.45*sk_pow(fractal(q*1.7+t),3.0);
    else if (pattern<8.5) n=clamp((fractal(q+.12)-fractal(q-.12))*.7+.5,0.0,1.0);
    else if (pattern<9.5) n=cellNoise(floor(q*4.0)/4.0+t*.2);
    else if (pattern<10.5) n=.5+.25*(sin(q.x+t+sin(q.y))+cos(q.y-t+sin(q.x)));
    else if (pattern<11.5) n=1.0-sk_smoothstep(.1,.32,length(fract(q+vec2(0.0,.5*mod(floor(q.x),2.0)))-.5));
    else if (pattern<12.5) n=sk_smoothstep(.025,.075,min(min(fract(q.x),1.0-fract(q.x)),min(fract(q.y),1.0-fract(q.y))))*(.4+.6*hash2(floor(q)));
    else if (pattern<13.5) n=mod(floor(q.x)+floor(q.y),2.0)<1.0?sin(fract(q.x)*3.14159):sin(fract(q.y)*3.14159);
    else if (pattern<14.5) n=(1.0-sk_smoothstep(.025,.24,abs(uv.y+.13*sin(q.x*.5+t)+.08*fractal(q*.65+t))))*fractal(q*.7+t*.3);
    else n=1.0-sk_smoothstep(.008,.065,abs(voronoi(q+vec2(sin(t),cos(t)))-voronoi(q+3.1)));
    return mix(src, mix(dark, light, clamp(sk_pow(max(0.0,n),1.0/detail),0.0,1.0))*src.a, opacity);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    pattern = p_pattern;
    scale = p_scale;
    time = aurea.time.x;
    speed = p_speed;
    angle = p_angle;
    seed = p_seed;
    detail = p_detail;
    opacity = p_opacity;
    dark = p_dark;
    light = p_light;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
