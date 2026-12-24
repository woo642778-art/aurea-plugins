// Bevel and Edge Light - ported to AUREA GLSL from SkSL.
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
float radius;
float direction;
float intensity;
float luma;
float shine;
vec4 light;
float heightAt(vec2 q) {
    vec4 value = sk_image(q);
    return luma > .5 ? dot(value.rgb, vec3(.2126, .7152, .0722)) : value.a;
}
vec4 sk_main(vec2 p) {
    vec4 src = sk_image(p);
    if (src.a <= .0001) return src;
    float a = radians(direction);
    vec2 offset = vec2(sin(a),-cos(a)) * radius;
    float edge = heightAt(p + offset) - heightAt(p - offset);
    float amount = clamp(edge * intensity, -1.0, 1.0);
    vec3 rgb = src.rgb / src.a;
    rgb += (amount > 0.0 ? (light.rgb-rgb) * (1.0+shine) : rgb) * amount;
    return vec4(clamp(rgb, 0.0, 1.0) * src.a, src.a);
}

vec4 aurea_main(vec2 uv) {
    radius = p_radius;
    direction = degrees(p_direction);
    intensity = p_intensity;
    luma = p_luma;
    shine = p_shine;
    light = p_light;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
