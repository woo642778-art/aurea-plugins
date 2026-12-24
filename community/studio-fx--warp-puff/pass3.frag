// Puff Warp - ported to AUREA GLSL from SkSL.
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
vec4 sk_soft(vec2 p) { return textureLod(t0_soft, p / aurea.region.zw, 0.0); }
vec2 size;
float amount;
float smoothness;
float highlight;
float wrap;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }








float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

float lumAt(vec2 p) {
    vec2 s = max(size, vec2(1.0));
    return float(sk_soft(clamp(p, vec2(0.5), s - 0.5)).r);
}

vec4 sampleWrapped(vec2 p) {
    vec2 s = max(size, vec2(1.0));
    if (wrap < 0.5) {
        if (p.x < -0.5 || p.x > s.x + 0.5 || p.y < -0.5 || p.y > s.y + 0.5) {
            return vec4(0.0);
        }
        vec2 mask = sk_smoothstep(-0.5, 0.5, p) * sk_smoothstep(-0.5, 0.5, s - p);
        return sk_image(clamp(p, vec2(0.5), s - 0.5)) * float(mask.x * mask.y);
    } else if (wrap < 1.5) {
        return sk_image(clamp(p, vec2(0.5), s - 0.5));
    } else if (wrap < 2.5) {
        vec2 q = fract(p / s) * s;
        return sk_image(clamp(q, vec2(0.5), s - 0.5));
    } else {
        vec2 m = mod(p / s, 2.0);
        vec2 r = 1.0 - abs(m - 1.0);
        return sk_image(clamp(r * s, vec2(0.5), s - 0.5));
    }
}

vec4 wholePicture(vec2 coord) {
    float u = pxu();
    float h = max(smoothness * 0.7, 3.0) * u;
    float tl = lumAt(coord + vec2(-h, -h));
    float tc = lumAt(coord + vec2(0.0, -h));
    float tr = lumAt(coord + vec2(h, -h));
    float ml = lumAt(coord + vec2(-h, 0.0));
    float mr = lumAt(coord + vec2(h, 0.0));
    float bl = lumAt(coord + vec2(-h, h));
    float bc = lumAt(coord + vec2(0.0, h));
    float br = lumAt(coord + vec2(h, h));
    float gx = (tr + 2.0 * mr + br - tl - 2.0 * ml - bl) * 0.25;
    float gy = (bl + 2.0 * bc + br - tl - 2.0 * tc - tr) * 0.25;
    vec2 gradRaw = vec2(gx, gy) * 3.2;
    float gLen = length(gradRaw);
    vec2 grad = gLen > 1e-4 ? gradRaw / (1.0 + 0.35 * gLen) : vec2(0.0);
    vec2 p = coord + grad * (amount * u);
    vec4 col = sampleWrapped(p);
    vec2 lightDir = normalize(vec2(-0.65, -0.75));
    float dirSign = clamp(amount / 35.0, -1.0, 1.0);
    float bevel = dot(-grad, lightDir) * dirSign;
    float shade = clamp(bevel, -1.0, 1.0) * clamp(highlight, 0.0, 1.0) * 0.45;
    col.rgb = clamp(col.rgb + vec3(shade) * col.a, vec3(0.0), vec3(col.a));
    return col;
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    amount = p_amount;
    smoothness = p_smoothness;
    highlight = p_highlight;
    wrap = p_wrap;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
