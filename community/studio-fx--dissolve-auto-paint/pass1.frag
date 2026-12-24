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
vec2 size;
float completion;
float brushSize;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }





float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec4 evalClamped(vec2 p) {
  return vec4(sk_image(clamp(p, vec2(0.5), size - 0.5)));
}

vec4 sk_main(vec2 coord) {
  float comp = clamp(completion, 0.0, 1.0);
  if (comp <= 0.001) {
    return sk_image(coord);
  }
  if (comp >= 0.999) {
    return vec4(0.0);
  }
  float ramp = sk_smoothstep(0.0, 0.4, comp);
  float stepPx = max(brushSize * max(pxu(), 0.001) * 0.45 * ramp, 0.25);
  vec4 m0 = vec4(0.0);
  vec4 s0 = vec4(0.0);
  vec4 m1 = vec4(0.0);
  vec4 s1 = vec4(0.0);
  vec4 m2 = vec4(0.0);
  vec4 s2 = vec4(0.0);
  vec4 m3 = vec4(0.0);
  vec4 s3 = vec4(0.0);
  for (int j = 0; j < 3; j++) {
    for (int i = 0; i < 3; i++) {
      vec2 o0 = vec2(-float(i), -float(j)) * stepPx;
      vec4 c0 = evalClamped(coord + o0);
      m0 += c0;
      s0 += c0 * c0;
      vec2 o1 = vec2(float(i), -float(j)) * stepPx;
      vec4 c1 = evalClamped(coord + o1);
      m1 += c1;
      s1 += c1 * c1;
      vec2 o2 = vec2(-float(i), float(j)) * stepPx;
      vec4 c2 = evalClamped(coord + o2);
      m2 += c2;
      s2 += c2 * c2;
      vec2 o3 = vec2(float(i), float(j)) * stepPx;
      vec4 c3 = evalClamped(coord + o3);
      m3 += c3;
      s3 += c3 * c3;
    }
  }
  float invN = 1.0 / 9.0;
  m0 *= invN;
  m1 *= invN;
  m2 *= invN;
  m3 *= invN;
  vec3 v0 = max(s0.rgb * invN - m0.rgb * m0.rgb, vec3(0.0));
  vec3 v1 = max(s1.rgb * invN - m1.rgb * m1.rgb, vec3(0.0));
  vec3 v2 = max(s2.rgb * invN - m2.rgb * m2.rgb, vec3(0.0));
  vec3 v3 = max(s3.rgb * invN - m3.rgb * m3.rgb, vec3(0.0));
  float e0 = v0.r + v0.g + v0.b;
  float e1 = v1.r + v1.g + v1.b;
  float e2 = v2.r + v2.g + v2.b;
  float e3 = v3.r + v3.g + v3.b;
  vec4 best = m0;
  float bestE = e0;
  if (e1 < bestE) {
    bestE = e1;
    best = m1;
  }
  if (e2 < bestE) {
    bestE = e2;
    best = m2;
  }
  if (e3 < bestE) {
    best = m3;
  }
  vec4 orig = vec4(sk_image(coord));
  vec4 blended = mix(orig, best, ramp);
  float outA = clamp(blended.a, 0.0, 1.0);
  vec3 outPremul = clamp(blended.rgb, vec3(0.0), vec3(outA));
  return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    brushSize = p_brushSize;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
