struct Aurea { vec4 resolution; vec4 time; vec4 layer; vec4 region; vec4 params[256]; };
layout(std140, binding=12) uniform AureaBlock { Aurea aurea; };
const float AUREA_PI = 3.14159265358979;
vec2 aurea_px_to_uv(vec2 p){return p/max(aurea.region.zw,vec2(1.0));}
vec2 aurea_uv_to_px(vec2 p){return p*aurea.region.zw;}
vec2 aurea_layer_uv(vec2 p){return (p*aurea.region.zw+aurea.region.xy)/aurea.layer.xy;}
vec2 aurea_uv_from_layer(vec2 p){return (p*aurea.layer.xy-aurea.region.xy)/aurea.region.zw;}
vec4 aurea_unpremultiply(vec4 c){return c.a > 0.0 ? vec4(c.rgb/c.a,c.a) : vec4(0.0);}
vec4 aurea_premultiply(vec4 c){return vec4(c.rgb*c.a,c.a);}
float aurea_luma(vec3 c){return dot(c,vec3(0.2126,0.7152,0.0722));}
