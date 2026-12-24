// True Squeeze - ported to AUREA GLSL from SkSL.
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
float amount;
float width;
float angle;
float center;
float mirrorEdges;
vec2 turn(vec2 p,float a){float c=cos(a),s=sin(a);return vec2(c*p.x-s*p.y,s*p.x+c*p.y);}
vec4 readLayer(vec2 uv){if(uv.x<0.0||uv.y<0.0||uv.x>1.0||uv.y>1.0)return vec4(0.0);vec2 s=((fromLayer * vec3(uv * layer,1.0)).xy / size);if(s.x<0.0||s.y<0.0||s.x>1.0||s.y>1.0)return vec4(0.0);return vec4(sk_image(s * size));}
vec2 borderUV(vec2 uv,float mirrorEdges){return mirrorEdges>.5?1.0-abs(mod(uv,2.0)-1.0):uv;}
float light(vec4 c){return c.a>.00001?dot(c.rgb/c.a,vec3(.2126,.7152,.0722)):0.0;}

vec4 sk_main(vec2 coord){vec2 tmLocalSize=max(layer,vec2(1.0));float unit=min(tmLocalSize.x,tmLocalSize.y),a=angle*.01745329252;vec2 q=turn((((toLayer * vec3(coord,1.0)).xy / layer)-.5)*tmLocalSize/unit,-a);float d=(q.y-center)/max(width,.001),weight=exp(-d*d*2.0);q.x/=max(.05,1.0+amount*weight);return readLayer(borderUV(turn(q,a)*unit/tmLocalSize+.5,mirrorEdges));}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    layer = aurea.layer.xy;
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    time = aurea.time.x;
    amount = p_amount;
    width = p_width;
    angle = p_angle;
    center = p_center;
    mirrorEdges = p_mirrorEdges;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
