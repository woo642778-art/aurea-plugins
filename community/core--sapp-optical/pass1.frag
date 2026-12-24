// Sapphire Optical Blur - ported to AUREA GLSL from SkSL.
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
float shape;
float radius;
float angle;
float threshold;
float stretch;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }



vec4 sk_main(vec2 p) {
    vec4 src=sk_image(p);
    float r=radius;
    if (shape>5.5 && shape<6.5) r*=clamp(length(p/size-center)*2.0,0.0,1.0);
    if (r<.01) return src;
    float a=radians(angle);
    vec2 axis=vec2(cos(a),sin(a)), off=vec2(-axis.y,axis.x);
    vec4 outc=vec4(src);
    float total=1.0;
    for(int i=0;i<12;++i) {
        float phi=float(i)*2.3999632;
        vec2 q=vec2(cos(phi),sin(phi))*sqrt((float(i)+.5)/12.0);
        if(shape>.5 && shape<1.5) q*=cos(.5236)/cos(mod(phi,1.0472)-.5236);
        if(shape>1.5 && shape<2.5) q=vec2((float(i)+.5)/6.0-1.0,0.0);
        if(shape>3.5 && shape<4.5) q=vec2((mod(float(i),4.0)-1.5)/1.5,(floor(float(i)/4.0)-1.0));
        if(shape>4.5 && shape<5.5) q=mod(float(i),2.0)<1.0?vec2(q.x,0.0):vec2(0.0,q.y);
        vec2 samplePt=p+(q.x*axis*stretch+q.y*off)*r;
        vec4 sample_k=sk_image(samplePt);
        if(shape>2.5 && shape<3.5) sample_k=vec4(sk_image(p+(samplePt-p)*1.3).r,sample_k.g,sk_image(p+(samplePt-p)*.72).b,sample_k.a);
        float w=shape>6.5?(1.0-sk_smoothstep(threshold,threshold+.18,length(vec3(sample_k.rgb-src.rgb)))):1.0;
        outc+=vec4(sample_k)*w; total+=w;
    }
    return vec4(outc/total);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    center = p_center;
    shape = p_shape;
    radius = p_radius;
    angle = p_angle;
    threshold = p_threshold;
    stretch = p_stretch;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
