// Anaglyph 3D - ported to AUREA GLSL from SkSL.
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
float view;
float convergence;
float vertical;
float balance;
float swap;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
float lum(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }

vec2 eyeClamp(vec2 p) { return clamp(p, vec2(0.5), size - 0.5); }
vec4 wholePicture(vec2 coord) {
    vec2 o = vec2(convergence, vertical) * pxu() * 0.5 * (swap > 0.5 ? -1.0 : 1.0);
    if (view > 2.5 && view < 3.5) {
        float hw = size.x * 0.5;
        bool right = coord.x >= hw;
        vec2 q = vec2((coord.x - (right ? hw : 0.0)) * 2.0, coord.y);
        return sk_image(eyeClamp(right ? q - o : q + o));
    }
    vec4 L = sk_image(eyeClamp(coord + o));
    vec4 R = sk_image(eyeClamp(coord - o));
    if (view > 3.5) {
        float row = mod(floor(coord.y / max(pxu(), 0.5)), 2.0);
        return row < 1.0 ? L : R;
    }
    float a = max(L.a, R.a);
    vec3 c = vec3(0);
    if (view < 0.5) c = vec3(lum(L.rgb), 0.0, lum(R.rgb));
    else if (view < 1.5) c = vec3(lum(L.rgb), lum(R.rgb), 0.0);
    else c = mix(vec3(lum(L.rgb), lum(R.rgb), lum(R.rgb)), vec3(L.r, R.g, R.b), balance);
    return vec4(min(c, vec3(a)), a);
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    view = p_view;
    convergence = p_convergence;
    vertical = p_vertical;
    balance = p_balance;
    swap = p_swap;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
