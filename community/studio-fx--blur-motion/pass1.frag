// Directional Motion Blur - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Studio FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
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
float blurLength;
float angle;
float zoom;
vec2 center;
float shutterBias;
float brightness;
float edgeMode;
float mixAmount;
vec2 hold(vec2 p) {
    bool fills = screen.x > -1.5 && screen.y > -1.5 && screen.x + screen.z < size.x + 1.5 && screen.y + screen.w < size.y + 1.5;
    return fills ? clamp(p, vec2(0.5), size - 0.5) : p;
}
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec4 sk_main(vec2 coord) {
    vec4 orig = vec4(sk_image(coord));
    if (mixAmount < 0.001) {
        return vec4(orig);
    }
    float rad = radians(angle);
    vec2 dir = vec2(cos(rad), sin(rad)) * (blurLength * pxu());
    vec2 cPx = center * size;
    vec2 toCoord = coord - cPx;
    vec2 maxC = max(size - vec2(0.5), vec2(0.5));
    vec4 acc = vec4(0.0);
    for (int i = 0; i < 25; i++) {
        float u = float(i) / 24.0;
        float t = (u - 0.5) + shutterBias * 0.5;
        vec2 p = coord + dir * t + toCoord * (zoom * t);
        if (edgeMode > 0.5) {
            if (p.x >= 0.0 && p.x <= size.x && p.y >= 0.0 && p.y <= size.y) {
                acc += vec4(sk_image(hold(p)));
            }
        } else {
            acc += vec4(sk_image(hold(p)));
        }
    }
    vec4 avg = acc / 25.0;
    float outA = clamp(avg.a, 0.0, 1.0);
    vec3 straight = outA > 1e-5 ? clamp((avg.rgb / outA) * brightness, 0.0, 1.0) : vec3(0.0);
    vec4 res = vec4(straight * outA, outA);
    return vec4(mix(orig, res, clamp(mixAmount, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    blurLength = p_blurLength;
    angle = degrees(p_angle);
    zoom = p_zoom;
    center = p_center;
    shutterBias = p_shutterBias;
    brightness = p_brightness;
    edgeMode = p_edgeMode;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
