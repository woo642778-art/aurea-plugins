// Sapphire Wipe - ported to AUREA GLSL from SkSL.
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
vec2 center;
float pattern;
float progress;
float feather;
float repeats;
float angle;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }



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
float thresholdAt(vec2 p) {
    vec2 a=turn(p-center,angle);
    vec2 c=a*vec2(size.x/size.y,1.0);
    vec2 q=a*repeats;
    float radius=length(c);
    float azimuth=atan(c.y,c.x)/6.2831853+0.5;
    if (pattern < .5) return clamp(a.x+.5,0.0,1.0);
    if (pattern < 1.5) return mix(.1,.7,mod(floor(q.x)+floor(q.y),2.0))+.18*fract(q.x);
    if (pattern < 2.5) return length(fract(q)-.5)*1.4142136;
    if (pattern < 3.5) return min(1.0,voronoi(q+seed));
    if (pattern < 4.5) return fractal(c*repeats+seed);
    if (pattern < 5.5) return min(1.0,length(fract(q+vec2(0.0,mod(floor(q.x),2.0)*.5))-.5)*1.4142136);
    if (pattern < 6.5) return azimuth;
    if (pattern < 7.5) return abs(azimuth-.5)*2.0;
    if (pattern < 8.5) return abs(fract(2.0*azimuth)-.5)*2.0;
    if (pattern < 9.5) return abs(fract(4.0*azimuth)-.5)*2.0;
    if (pattern < 10.5) return fract(radius*repeats);
    if (pattern < 11.5) return min(1.0,radius / (0.5+0.23*cos(azimuth*31.415927)));
    if (pattern < 12.5) return min(1.0,2.0*max(abs(a.x),abs(a.y)));
    if (pattern < 13.5) return fract(q.x);
    if (pattern < 14.5) return hash2(floor(q)+seed);
    if (pattern < 15.5) return .5+.5*sin(q.x+sin(q.y*2.0)+sin(q.x+q.y));
    if (pattern < 16.5) return .5+.5*sin(q.x+4.0*fractal(q+seed));
    if (pattern < 17.5) return mod(floor(q.x)+floor(q.y),2.0)<1.0?fract(q.x):fract(q.y);
    if (pattern < 18.5) return .5+.25*(cos(q.x*9.0)+cos((q.x+q.y*.16)*9.0));
    if (pattern < 19.5) return hash2(floor(p*size)+seed)*.55+.45*fractal(q);
    if (pattern < 20.5) return min(1.0,voronoi(q)*1.1 + .22*cellNoise(q*.4+seed));
    if (pattern < 21.5) return fract(min(1.0,voronoi(q*2.0))*.72 + .28*hash2(floor(q)+seed));
    return .55*fractal(q*.45+seed)+.45*min(1.0,voronoi(q));
}
vec4 sk_main(vec2 p) {
    vec4 src=sk_image(p);
    if (progress<=0.0) return src;
    if (progress>=1.0) return vec4(0.0);
    float cut=thresholdAt(p/max(size,vec2(1.0)));
    float f=max(feather,.00025);
    return src*sk_smoothstep(progress-f,progress+f,cut);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    center = p_center;
    pattern = p_pattern;
    progress = p_progress;
    feather = p_feather;
    repeats = p_repeats;
    angle = p_angle;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
