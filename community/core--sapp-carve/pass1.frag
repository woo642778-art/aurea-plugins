// Sapphire Matte Detail - ported to AUREA GLSL from SkSL.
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
float operation;
float radius;
float strength;
float direction;
vec4 sk_main(vec2 p) {
    vec4 c=sk_image(p);
    float a=radians(direction);
    vec2 d=vec2(cos(a),sin(a))*radius;
    vec4 x=sk_image(p+d), y=sk_image(p-d);
    vec4 v=sk_image(p+vec2(-d.y,d.x)), w=sk_image(p+vec2(d.y,-d.x));
    float lo=min(c.a,min(min(x.a,y.a),min(v.a,w.a)));
    float hi=max(c.a,max(max(x.a,y.a),max(v.a,w.a)));
    if (operation<.5) return c * (mix(c.a,lo,strength)/max(c.a,.0001));
    if (operation<1.5) {
        vec4 spread=x.a>y.a?x:y;
        if (v.a>spread.a) spread=v;
        if (w.a>spread.a) spread=w;
        if (spread.a<c.a) spread=c;
        return mix(c,spread,strength);
    }
    float edge=clamp(hi-lo,0.0,1.0)*strength;
    if (operation<2.5) return vec4(mix(c.rgb,vec3(c.a),edge),c.a);
    if (operation<3.5) return vec4(c.rgb*(1.0-edge),c.a);
    float shade=clamp(float(x.a-y.a)*.5+.5,0.0,1.0);
    return vec4(mix(c.rgb,vec3(shade*c.a),edge),c.a);
}

vec4 aurea_main(vec2 uv) {
    operation = p_operation;
    radius = p_radius;
    strength = p_strength;
    direction = p_direction;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
