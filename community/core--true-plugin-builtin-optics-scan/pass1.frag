// True Glow Scan - ported to AUREA GLSL from SkSL.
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
float position;
float speed;
float width;
float angle;
float radius;
float threshold;
float intensity;
float preserveAlpha;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }















vec2 turn(vec2 p,float a){float c=cos(a),s=sin(a);return vec2(c*p.x-s*p.y,s*p.x+c*p.y);}
vec4 readLayer(vec2 uv){if(uv.x<0.0||uv.y<0.0||uv.x>1.0||uv.y>1.0)return vec4(0.0);vec2 s=((fromLayer * vec3(uv * layer,1.0)).xy / size);if(s.x<0.0||s.y<0.0||s.x>1.0||s.y>1.0)return vec4(0.0);return vec4(sk_image(s * size));}
vec2 borderUV(vec2 uv,float mirrorEdges){return mirrorEdges>.5?1.0-abs(mod(uv,2.0)-1.0):uv;}
float light(vec4 c){return c.a>.00001?dot(c.rgb/c.a,vec3(.2126,.7152,.0722)):0.0;}

float band(vec2 uv){vec2 v=vec2(cos(angle*.01745329252),sin(angle*.01745329252));vec2 tmLocalSize=max(layer,vec2(1.0));float extent=dot(abs(v),tmLocalSize);float x=dot((uv-.5)*tmLocalSize,v)/max(extent,1.0)+.5;float scanPosition=abs(speed)<.000001?position:fract(position+time*speed);return 1.0-sk_smoothstep(width*.15,max(width*.5,.00001),abs(x-scanPosition));}
vec4 bright(vec2 uv){vec4 c=readLayer(uv);return c*band(uv)*sk_smoothstep(threshold,min(1.0,threshold+.12),light(c));}
vec4 sk_main(vec2 coord){vec2 uv=((toLayer * vec3(coord,1.0)).xy / layer);vec4 src=readLayer(uv);if(intensity<=.00001){return src;}vec4 g=bright(uv)*2.0;for(int i=0;i<8;i++){float a=float(i)*.7853981634;g+=bright(uv+vec2(cos(a),sin(a))*radius/max(layer,vec2(1.0)));}g*=intensity*.1;float alpha=preserveAlpha>.5?src.a:clamp(src.a+g.a,0.0,1.0);return vec4(min(src.rgb+g.rgb,vec3(alpha)),alpha);}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    layer = aurea.layer.xy;
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    time = aurea.time.x;
    position = p_position;
    speed = p_speed;
    width = p_width;
    angle = p_angle;
    radius = p_radius;
    threshold = p_threshold;
    intensity = p_intensity;
    preserveAlpha = p_preserveAlpha;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
