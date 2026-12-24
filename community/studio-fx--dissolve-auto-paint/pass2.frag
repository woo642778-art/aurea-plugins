// Paint Dissolve - ported to AUREA GLSL from SkSL.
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
vec4 sk_painted(vec2 p) { return textureLod(t0_painted, p / aurea.region.zw, 0.0); }
vec2 size;
float completion;
float brushSize;
float relief;
float saturation;
float strokeSoftness;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }










float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

float hash21(vec2 p) {
  p = fract(p * vec2(123.34, 456.21));
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
}

float vnoise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  float a = hash21(i);
  float b = hash21(i + vec2(1.0, 0.0));
  float c = hash21(i + vec2(0.0, 1.0));
  float d = hash21(i + vec2(1.0, 1.0));
  return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float lumOf(vec4 c) {
  return dot(c.rgb, vec3(0.299, 0.587, 0.114));
}

vec4 wholePicture(vec2 coord) {
  float comp = clamp(completion, 0.0, 1.0);
  if (comp <= 0.001) {
    return sk_image(coord);
  }
  if (comp >= 0.999) {
    return vec4(0.0);
  }
  float ramp = sk_smoothstep(0.0, 0.4, comp);
  vec4 pCol = vec4(sk_painted(coord));
  float a = pCol.a;
  vec3 rgb = a > 1e-4 ? pCol.rgb / a : vec3(0.0);
  float d = max(brushSize * max(pxu(), 0.001) * 0.25, 1.0);
  float lumL = lumOf(vec4(sk_painted(clamp(coord - vec2(d, 0.0), vec2(0.5), size - 0.5))));
  float lumR = lumOf(vec4(sk_painted(clamp(coord + vec2(d, 0.0), vec2(0.5), size - 0.5))));
  float lumU = lumOf(vec4(sk_painted(clamp(coord - vec2(0.0, d), vec2(0.5), size - 0.5))));
  float lumD = lumOf(vec4(sk_painted(clamp(coord + vec2(0.0, d), vec2(0.5), size - 0.5))));
  vec2 grad = vec2(lumR - lumL, lumD - lumU);
  float scalePx = max(brushSize * max(pxu(), 0.001) * 2.2, 4.0);
  vec2 uv = coord / scalePx;
  vec2 seedOff = vec2(seed * 7.13, seed * 11.71);
  float ang = 0.65 + (vnoise(uv * 0.45 + seedOff) - 0.5) * 2.4;
  float ca = cos(ang);
  float sa = sin(ang);
  vec2 rotUv = vec2(uv.x * ca - uv.y * sa, uv.x * sa + uv.y * ca);
  float dabBase = vnoise(rotUv * vec2(0.75, 2.2) + seedOff);
  float bristle = vnoise(rotUv * vec2(1.4, 8.5) + seedOff * 1.7);
  float coarse = vnoise(uv * 0.35 + seedOff * 0.5);
  float strokeField = clamp(coarse * 0.38 + dabBase * 0.42 + bristle * 0.2, 0.0, 1.0);
  float ridge = (grad.x * 0.7 - grad.y * 0.7) * 2.4 + (bristle - 0.5) * 0.35;
  rgb = clamp(rgb + vec3(ridge * relief * ramp * 0.45), 0.0, 1.0);
  float luma = dot(rgb, vec3(0.299, 0.587, 0.114));
  rgb = clamp(mix(vec3(luma), rgb, 1.0 + saturation * 0.9 * ramp), 0.0, 1.0);
  float edge = clamp(strokeSoftness * 0.5, 0.015, 0.3);
  float thresh = comp * (1.0 + 2.0 * edge) - edge;
  float dabMask = sk_smoothstep(thresh - edge, thresh + edge, strokeField);
  float paintRim = sk_smoothstep(thresh - edge, thresh, strokeField) * (1.0 - sk_smoothstep(thresh, thresh + edge * 1.4, strokeField));
  rgb = clamp(rgb + vec3(paintRim * relief * 0.22 * ramp), 0.0, 1.0);
  float outA = clamp(a * dabMask, 0.0, 1.0);
  return vec4(vec3(rgb * outA), float(outA));
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    brushSize = p_brushSize;
    relief = p_relief;
    saturation = p_saturation;
    strokeSoftness = p_strokeSoftness;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
