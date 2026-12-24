// Simple Blur - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Compositor FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return sk_layer(p); }
vec4 screen;
vec2 size;
vec4 sk_hblur(vec2 p) { return textureLod(t0_hblur, p / aurea.region.zw, 0.0); }
float blurriness;
float dimensions;
float repeatEdges;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
vec4 tap(vec2 p) {
    if (repeatEdges > 0.5) return sk_hblur(clamp(p, vec2(0.5), size - 0.5));
    if (p.y < 0.0 || p.y > size.y) return vec4(0.0);
    return sk_hblur(p);
}
vec4 wholePicture(vec2 coord) {
    float r = blurriness * pxu();
    if ((dimensions > 0.5 && dimensions < 1.5) || r < 0.5) return tap(coord);
    vec4 sum = vec4(0.0);
    float tw = 0.0;
    for (int i = 0; i < 32; i++) {
        float y = (float(i) + 0.5) / 16.0 - 1.0;
        float w = exp(-4.5 * y * y);
        sum += vec4(tap(coord + vec2(0.0, y * r))) * w;
        tw += w;
    }
    return vec4(sum / tw);
}
vec4 sk_main(vec2 coord) {
    if (repeatEdges < 0.5) return vec4(wholePicture(coord));
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    blurriness = p_blurriness;
    dimensions = p_dimensions;
    repeatEdges = p_repeatEdges;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
