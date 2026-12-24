// Film Halation - ported to AUREA GLSL from SkSL.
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
float threshold;
float edgeFocus;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }





float pxu() { return max(min(screen.z, screen.w), 1.0) * 2.0 / 1080.0; }
float sampleLum(vec2 p) {
  vec4 s = sk_image(p);
  float a = float(s.a);
  vec3 rgb = a > 1e-5 ? vec3(s.rgb) / a : vec3(0.0);
  return dot(rgb, vec3(0.42, 0.43, 0.15)) * a;
}
vec4 sk_main(vec2 coord) {
  vec2 lo = vec2(0.5);
  vec2 hiB = max(size - 0.5, vec2(0.5));
  vec2 c = clamp(coord, lo, hiB);
  vec4 s = sk_image(c);
  float a = float(s.a);
  vec3 rgb = a > 1e-5 ? vec3(s.rgb) / a : vec3(0.0);
  float lum = dot(rgb, vec3(0.42, 0.43, 0.15));
  float t = clamp(threshold, 0.0, 0.98);
  float ex = clamp((lum - t) / max(1.0 - t, 0.02), 0.0, 1.0);
  float base = sk_pow(max(ex, 1e-5), 1.25) * sk_smoothstep(0.0, 0.07, ex);
  float stepPx = max(1.5 * pxu() * 0.5, 1.0);
  float nL = sampleLum(clamp(c + vec2(-stepPx, 0.0), lo, hiB));
  float nR = sampleLum(clamp(c + vec2(stepPx, 0.0), lo, hiB));
  float nU = sampleLum(clamp(c + vec2(0.0, -stepPx), lo, hiB));
  float nD = sampleLum(clamp(c + vec2(0.0, stepPx), lo, hiB));
  float minN = min(min(nL, nR), min(nU, nD));
  float edgeBoost = clamp((lum * a - minN) * 2.4, 0.0, 1.0);
  float w = base * mix(1.0, 0.5 + 1.35 * edgeBoost, edgeFocus);
  float v = clamp(w * a, 0.0, 1.0);
  return vec4(v, v, v, 1.0);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    threshold = p_threshold;
    edgeFocus = p_edgeFocus;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
