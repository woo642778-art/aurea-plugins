// True Pixel Sort - ported to AUREA GLSL from SkSL.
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
float stepPixels;
float angle;
float low;
float high;
float reverse;
float amount;
vec2 turn(vec2 p,float a){float c=cos(a),s=sin(a);return vec2(c*p.x-s*p.y,s*p.x+c*p.y);}
vec4 readLayer(vec2 uv){if(uv.x<0.0||uv.y<0.0||uv.x>1.0||uv.y>1.0)return vec4(0.0);vec2 s=((fromLayer * vec3(uv * layer,1.0)).xy / size);if(s.x<0.0||s.y<0.0||s.x>1.0||s.y>1.0)return vec4(0.0);return vec4(sk_image(s * size));}
vec2 borderUV(vec2 uv,float mirrorEdges){return mirrorEdges>.5?1.0-abs(mod(uv,2.0)-1.0):uv;}
float light(vec4 c){return c.a>.00001?dot(c.rgb/c.a,vec3(.2126,.7152,.0722)):0.0;}
void order(inout vec4 a,inout vec4 b){if((light(a)-light(b))*(reverse>.5?-1.0:1.0)>0.0){vec4 t=a;a=b;b=t;}}
vec4 sk_main(vec2 coord){vec4 src=readLayer(((toLayer * vec3(coord,1.0)).xy / layer));if(amount<=.00001){return src;}vec2 tmLocalSize=max(layer,vec2(1.0));float a=angle*.01745329252,s=max(1.0,stepPixels);vec2 q=turn((((toLayer * vec3(coord,1.0)).xy / layer)-.5)*tmLocalSize,-a);float index=mod(floor(q.x/s),8.0),base=floor(q.x/(s*8.0))*s*8.0;float row=(floor(q.y/s)+.5)*s;vec4 c0=readLayer(turn(vec2(base+(0.0+.5)*s,row),a)/tmLocalSize+.5);vec4 c1=readLayer(turn(vec2(base+(1.0+.5)*s,row),a)/tmLocalSize+.5);vec4 c2=readLayer(turn(vec2(base+(2.0+.5)*s,row),a)/tmLocalSize+.5);vec4 c3=readLayer(turn(vec2(base+(3.0+.5)*s,row),a)/tmLocalSize+.5);vec4 c4=readLayer(turn(vec2(base+(4.0+.5)*s,row),a)/tmLocalSize+.5);vec4 c5=readLayer(turn(vec2(base+(5.0+.5)*s,row),a)/tmLocalSize+.5);vec4 c6=readLayer(turn(vec2(base+(6.0+.5)*s,row),a)/tmLocalSize+.5);vec4 c7=readLayer(turn(vec2(base+(7.0+.5)*s,row),a)/tmLocalSize+.5);float valid=1.0;valid*=c0.a>.995&&light(c0)>=low&&light(c0)<=high?1.0:0.0;valid*=c1.a>.995&&light(c1)>=low&&light(c1)<=high?1.0:0.0;valid*=c2.a>.995&&light(c2)>=low&&light(c2)<=high?1.0:0.0;valid*=c3.a>.995&&light(c3)>=low&&light(c3)<=high?1.0:0.0;valid*=c4.a>.995&&light(c4)>=low&&light(c4)<=high?1.0:0.0;valid*=c5.a>.995&&light(c5)>=low&&light(c5)<=high?1.0:0.0;valid*=c6.a>.995&&light(c6)>=low&&light(c6)<=high?1.0:0.0;valid*=c7.a>.995&&light(c7)>=low&&light(c7)<=high?1.0:0.0;if(valid<.5){return src;}order(c0,c1);order(c2,c3);order(c4,c5);order(c6,c7);order(c0,c2);order(c1,c3);order(c4,c6);order(c5,c7);order(c1,c2);order(c5,c6);order(c0,c4);order(c3,c7);order(c1,c5);order(c2,c6);order(c1,c4);order(c3,c6);order(c2,c4);order(c3,c5);order(c3,c4);vec4 sorted=c0;if(index>=1.0)sorted=c1;if(index>=2.0)sorted=c2;if(index>=3.0)sorted=c3;if(index>=4.0)sorted=c4;if(index>=5.0)sorted=c5;if(index>=6.0)sorted=c6;if(index>=7.0)sorted=c7;return mix(src,sorted,amount);}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    layer = aurea.layer.xy;
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    time = aurea.time.x;
    stepPixels = p_stepPixels;
    angle = p_angle;
    low = p_low;
    high = p_high;
    reverse = p_reverse;
    amount = p_amount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
